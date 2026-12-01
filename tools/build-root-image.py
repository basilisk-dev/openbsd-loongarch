#!/usr/bin/env python3
"""Create an FFS root fixture with an sd-readable disklabel."""
import argparse
import functools
import operator
import os
from pathlib import Path
import struct
import subprocess
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--ffs-version', type=int, choices=(1, 2), default=1)
parser.add_argument("--source", type=Path, default=root / "tools/fixtures/root")
parser.add_argument("--output", type=Path, default=root / "build/root-test.img")
parser.add_argument('--size-mib', type=int, default=32, help='FFS image size in MiB')
args = parser.parse_args()
if args.size_mib <= 0:
    parser.error('--size-mib must be positive')
image = args.output
subprocess.run([str(root / "build/host/makefs/makefs"), "-t", "ffs", "-s", str(args.size_mib)+"m",
                "-o", f"rdroot,minfree=0,fsize=512,bsize=4096,density=4096,version={args.ffs_version}",
                str(image), str(args.source)], check=True,
               env=dict(os.environ, OPENBSD_MAKEFS_ROOT_OWNER="1"))
# The release's rdroot label leaves d_nsectors=0, which the RAM-disk path
# accepts but checkdisklabel() rejects for sd. Set consistent one-track
# geometry using its existing d_secpercyl and recompute the native checksum.
# Offsets are the OpenBSD 8.0 on-disk disklabel ABI (sys/sys/disklabel.h).
with image.open("r+b") as stream:
    stream.seek(512)
    label = bytearray(stream.read(512))
    assert struct.unpack_from("<I", label)[0] == 0x82564557
    assert struct.unpack_from("<I", label, 132)[0] == 0x82564557
    assert struct.unpack_from("<I", label, 40)[0] == 512
    assert struct.unpack_from("<I", label, 44)[0] == 0
    sectors = struct.unpack_from("<I", label, 56)[0]
    assert sectors * 512 == image.stat().st_size
    struct.pack_into("<H", label, 4, 4)  # DTYPE_SCSI
    struct.pack_into("<I", label, 44, sectors)
    nparts = struct.unpack_from("<H", label, 138)[0]
    assert nparts == 3
    struct.pack_into("<H", label, 136, 0)
    length = 148 + 16 * nparts
    checksum = functools.reduce(operator.xor,
        struct.unpack("<" + "H" * (length // 2), label[:length]), 0)
    struct.pack_into("<H", label, 136, checksum)
    stream.seek(512)
    stream.write(label)
print(image)
