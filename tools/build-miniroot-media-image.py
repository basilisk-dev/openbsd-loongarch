#!/usr/bin/env python3
"""Stage a guest test of the LoongArch miniroot GPT/ESP/FFS layout."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--kernel', type=Path, required=True)
parser.add_argument('--loader', type=Path, required=True)
args = parser.parse_args()
out = root / 'build/miniroot-media'
out.mkdir(exist_ok=True)
stage = out / 'root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root / 'build/gpt-newfs-test-root', stage, symlinks=True)
shutil.copy2(args.kernel, stage / 'kernel-input')
shutil.copy2(args.loader, stage / 'loader-input')
shutil.copy2(root / 'port/etc/etc.loongarch64/disktab', stage / 'etc/disktab')
(stage / 'dev/zero').touch()
manifest = out / 'devices.txt'
manifest.write_text((root / 'build/gpt-newfs-devices.txt').read_text() +
                    'dev/zero c 666 2 12\n')
(stage / 'etc/shell-check.sh').write_text('''#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
mount -u -w /
trap 'status=$?; sync; if test "$status" -ne 0; then printf "MINIROOT_MEDIA_FAILED: %s\\n" "$status"; /sbin/halt -p; fi' EXIT
dd if=/dev/zero of=/nested.img bs=512 count=131072
vnconfig -v -t miniroot /nested.img
fdisk -gy -b 32768 vnd0
echo '/ *' | disklabel -wAT- vnd0
newfs -t msdos -L boot -c1 -F16 /dev/rvnd0i
mkdir -p /mnt/efi /mnt/ffs
mount -o-l /dev/vnd0i /mnt/efi
mkdir -p /mnt/efi/efi/boot
cp /loader-input /mnt/efi/efi/boot/bootloongarch64.efi
umount /mnt/efi
newfs -O 1 -m 0 -o space -i 524288 /dev/rvnd0a
mount /dev/vnd0a /mnt/ffs
cp /kernel-input /mnt/ffs/bsd
ln /mnt/ffs/bsd /mnt/ffs/bsd.rd
umount /mnt/ffs
fsck_ffs -fn /dev/rvnd0a
vnconfig -u vnd0
vnconfig vnd0 /nested.img
mount -r /dev/vnd0i /mnt/efi
cmp /loader-input /mnt/efi/efi/boot/bootloongarch64.efi
umount /mnt/efi
mount -r /dev/vnd0a /mnt/ffs
cmp /kernel-input /mnt/ffs/bsd
cmp /kernel-input /mnt/ffs/bsd.rd
umount /mnt/ffs
vnconfig -u vnd0
printf 'MINIROOT_MEDIA_OK: 64 MiB GPT, FAT16 loader and FFS1 ramdisk kernel\\n'
''')
subprocess.run(['python3', str(root / 'tools/build-root-image.py'), '--source',
                str(stage), '--output', str(out / 'init-test.img'),
                '--size-mib', '256'], check=True,
               env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=
                        str(manifest)))
