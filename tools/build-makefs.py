#!/usr/bin/env python3
"""Build the release FFS image writer on Linux, without altering upstream."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
src = root / "upstream/openbsd-8.0/usr.sbin/makefs"
out = root / "build/host/makefs"
compat = root / "tools/host/makefs"
out.mkdir(parents=True, exist_ok=True)
# Adapt host interfaces and the disk-image layout details described below.
shutil.copytree(src, out / "src", dirs_exist_ok=True)
p = out / "src/makefs.c"
s = p.read_text().replace("\tENTRY(cd9660),", "").replace("\tENTRY(msdos),", "")
p.write_text(s)
p = out / "src/ffs/mkfs.c"
s = p.read_text()
# Match release sbin/newfs/mkfs.c: fsck expects zero cylinders in the
# final group when fs_cpg is one. makefs otherwise produces an image that
# release fsck flags as SUMMARY INFORMATION BAD before any guest writes.
needle = "acg.cg_ncyl = howmany(acg.cg_ndblk,\n\t\t\t    sblock.fs_fpg / sblock.fs_cpg);"
assert s.count(needle) == 1
s = s.replace(needle, "acg.cg_ncyl = 0;")
# Match newfs -O2 and the standalone FFS2 reader: use the standard 64 KiB
# superblock location instead of makefs's compact-image 8 KiB exception.
needle = "#if 0 /* XXX makefs is used for small filesystems. */"
assert s.count(needle) == 1
s = s.replace(needle, "#if 1 /* Standard FFS2 layout for bootable disk fixtures. */")
# Match newfs metadata shared by both FFS formats, including fields checked
# by fsck even when old rotational geometry is otherwise unused by FFS2.
fields = ('sblock.fs_cpg = 1;', 'sblock.fs_nrpos = 1;',
          'sblock.fs_nspf = sblock.fs_fsize / sectorsize;',
          'sblock.fs_postblformat = 1;', 'sblock.fs_inodefmt = FS_44INODEFMT;')
for field in fields:
    needle = "\t\t" + field
    assert s.count(needle) == 1
    s = s.replace(needle, "")
needle = "\tif (Oflag <= 1) {\n\t\tsblock.fs_magic = FS_UFS1_MAGIC;"
assert s.count(needle) == 1
s = s.replace(needle, "\n".join("\t" + field for field in fields) + "\n" + needle)
p.write_text(s)
p = out / "src/ffs.c"
s = p.read_text().replace("cur->inode->st.st_flags", "0").replace("cur->inode->st.st_gen", "0")
needle = "fsopts->size += (SBLOCK_UFS1 + SBLOCKSIZE) * ncg;"
assert s.count(needle) == 1
s = s.replace(needle, "fsopts->size += ((ffs_opts->version == 2 ? SBLOCK_UFS2 : SBLOCK_UFS1) + SBLOCKSIZE) * ncg;")
s = s.replace("dp = getdiskbyname(buf);", 'errx(1, "host build: disktab lookup unsupported; use rdroot");\n\t\tdp = NULL;')
p.write_text(s)
p = out / "src/walk.c"
s = p.read_text()
needle = '\t\tif (S_ISSOCK(stbuf.st_mode & S_IFMT))'
assert needle in s
s = '#include "devices.h"\n' + s.replace(needle,
    '\t\thost_device_metadata(rp, &stbuf);\n' + needle)
p.write_text(s)
inc = out / "include"
inc.mkdir(exist_ok=True)
if not (inc / "ufs").exists():
    (inc / "ufs").symlink_to(root / "upstream/openbsd-8.0/sys/ufs", target_is_directory=True)
(inc / "sys").mkdir(exist_ok=True)
(inc / "machine").mkdir(exist_ok=True)
for name in ("disklabel.h", "uuid.h"):
    shutil.copyfile(root / "upstream/openbsd-8.0/sys/sys" / name, inc / "sys" / name)
shutil.copyfile(root / "port/sys/arch/loongarch64/include/disklabel.h", inc / "machine/disklabel.h")
shutil.copyfile(root / "upstream/openbsd-8.0/lib/libutil/fmt_scaled.c", out / "fmt_scaled.c")
names = ["makefs.c", "walk.c", "xmalloc.c", "ffs.c"]
names += ["ffs/" + n + ".c" for n in
          "ffs_alloc ffs_balloc ffs_subr ffs_tables ufs_bmap buf mkfs".split()]
cmd = [os.environ.get("HOSTCC", "cc"), "-O2", "-g", "-D_GNU_SOURCE",
       "-include", str(compat / "compat.h"), "-I", str(compat), "-I", str(inc),
       "-I", str(out / "src"), *[str(out / "src" / n) for n in names],
       str(out / "fmt_scaled.c"),
       "-lbsd", "-o", str(out / "makefs")]
subprocess.run(cmd, check=True)
print(out / "makefs")
