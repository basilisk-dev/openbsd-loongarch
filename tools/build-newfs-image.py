#!/usr/bin/env python3
"""Stage disklabel/newfs with a blank disposable vnode-disk backing file."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--gpt', action='store_true', help='create GPT and an EFI partition in the guest')
args = parser.parse_args()
image_name = 'gpt-newfs' if args.gpt else 'newfs'
stage = root/'build'/f'{image_name}-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/vnd-test-root', stage, symlinks=True)
with (stage/'nested.img').open('wb') as stream:
    stream.truncate((128 if args.gpt else 32) * 1024 * 1024)
for name in ('disklabel', 'newfs', 'fdisk', 'newfs_msdos', 'mount_msdos'):
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'sbin'/name),
        str(root/'build/base-programs'/name/name)], check=True)
(stage/'sbin/mount_mfs').symlink_to('newfs')
script = (root/'bootstrap/user/newfs-check.sh').read_text()
if args.gpt:
    script = script.replace('mkdir -p /mnt/vnd', '''vnconfig vnd0 /nested.img
fdisk -gy -b 131072 vnd0
fdisk vnd0
vnconfig -u vnd0
vnconfig vnd0 /nested.img
mkdir -p /mnt/efi
for fat_type in 12 16 32; do
case "$fat_type" in
12) cluster_sectors=64 ;;
16) cluster_sectors=4 ;;
32) cluster_sectors=1 ;;
esac
newfs_msdos -F "$fat_type" -c "$cluster_sectors" /dev/rvnd0i
mount -t msdos /dev/vnd0i /mnt/efi
mkdir -p /mnt/efi/EFI/BOOT
cp /expected /mnt/efi/EFI/BOOT/port-test.bin
umount /mnt/efi
mount -r -t msdos /dev/vnd0i /mnt/efi
cmp /expected /mnt/efi/EFI/BOOT/port-test.bin
umount /mnt/efi
if test "$fat_type" != 32; then
    dd if=/dev/rvnd0i of=/fat${fat_type}.img bs=65536
fi
printf 'FAT%s_OK: format, writes and remount\\n' "$fat_type"
done
vnconfig -u vnd0
printf 'ESP_OK: FAT32 format, EFI directory writes and remount\\n'
printf 'GPT_OK: initialized GPT with EFI and OpenBSD partitions\\n'
mkdir -p /mnt/vnd''', 1)
(stage/'etc/newfs-check.sh').write_text(script)
manifest = root/'build/vnd-devices.txt'
if args.gpt:
    manifest = root/'build/gpt-newfs-devices.txt'
    entries = (root/'build/vnd-devices.txt').read_text()
    for device, kind, major in (('vnd0i', 'b', 14), ('rvnd0i', 'c', 41)):
        (stage/'dev'/device).touch()
        entries += f'dev/{device} {kind} 600 {major} 8\n'
    manifest.write_text(entries)
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', str(root/'build'/f'{image_name}-test.img'), '--size-mib', '384' if args.gpt else '96'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(manifest)))
