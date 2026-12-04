#!/usr/bin/env python3
"""Embed a minimal release init/shell filesystem using release rdsetroot."""
import argparse
import os
from pathlib import Path
import subprocess
import shutil

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--kernel', type=Path, help='copy and embed an already linked RAMDISK kernel')
parser.add_argument('--output-dir', type=Path, help='independent output directory')
args = parser.parse_args()
out = (args.output_dir or root / 'build/kernel/RAMDISK').resolve()
out.mkdir(parents=True, exist_ok=True)
kernel = out / 'bsd.rd'
if args.kernel and args.kernel.resolve() == kernel:
    parser.error('--kernel must differ from the output bsd.rd')
host = root / 'build/host/rdsetroot'
subprocess.run(['cc', '-O2', '-DELF_SYMTAB=".symtab"',
                '-DELF_STRTAB=".strtab"', '-include', str(root / 'tools/host/compat.h'),
                str(root / 'upstream/openbsd-8.0/usr.sbin/rdsetroot/rdsetroot.c'),
                '-lelf', '-lbsd', '-o', str(host)], check=True)
if args.kernel:
    shutil.copyfile(args.kernel, kernel)
else:
    subprocess.run(['ld.lld', '-m', 'elf64loongarch', '-X', '--no-relax', '-T',
                    str(root / 'port/sys/arch/loongarch64/conf/kern.ldscript'),
                    str(root / 'build/kernel/RAMDISK/kernel-core.o'),
                    '-o', str(kernel)], check=True)
stage = out / 'root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root / 'build/init-test-root', stage, symlinks=True)
(stage / 'tmp').mkdir(exist_ok=True)
(stage / 'dev/rd0a').touch()
(stage / 'etc/fstab').write_text('/dev/rd0a / ffs rw 1 1\n')
manifest = out / 'devices.txt'
manifest.write_text((root / 'build/init-devices.txt').read_text() +
                    'dev/rd0a b 600 8 0\n')
for name in ('mount', 'mount_ffs'):
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage / 'sbin' / name),
                    str(root / 'build/base-programs' / name / name)], check=True)
(stage / 'etc/ramdisk-check.sh').write_text('''#!/bin/sh
set -eu
trap 'status=$?; if test "$status" -ne 0; then printf "RAMDISK_FAILED: %s\\n" "$status"; /sbin/halt -p; fi' EXIT
/usr/bin/uname -sm
/bin/sh /etc/shell-check.sh
/sbin/mount -u -w /
printf 'embedded root write/read\\n' > /tmp/ramdisk-data
[ "$(/bin/cat /tmp/ramdisk-data)" = 'embedded root write/read' ]
printf 'RAMDISK_WRITE_OK\\n'
''')
image = out / 'root.fs'
subprocess.run(['python3', str(root / 'tools/build-root-image.py'),
                '--source', str(stage), '--output',
                str(image), '--size-mib', '8'], check=True,
               env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=
                        str(manifest)))
size = int(subprocess.check_output([str(host), '-s', str(kernel)]))
assert size == image.stat().st_size == 8 * 1024 * 1024
subprocess.run([str(host), str(kernel), str(image)], check=True)
extracted = out / 'extracted.fs'
subprocess.run([str(host), '-x', str(kernel), str(extracted)], check=True)
assert extracted.read_bytes() == image.read_bytes()
print(f'RAMDISK_IMAGE_OK: embedded and extracted {size} bytes: {kernel}')
