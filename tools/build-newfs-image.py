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
    stream.truncate(32 * 1024 * 1024)
for name in ('disklabel', 'newfs', 'fdisk'):
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'sbin'/name),
        str(root/'build/base-programs'/name/name)], check=True)
(stage/'sbin/mount_mfs').symlink_to('newfs')
script = (root/'bootstrap/user/newfs-check.sh').read_text()
if args.gpt:
    script = script.replace('mkdir -p /mnt/vnd', '''vnconfig vnd0 /nested.img
fdisk -gy -b 8192 vnd0
fdisk vnd0
vnconfig -u vnd0
printf 'GPT_OK: initialized GPT with EFI and OpenBSD partitions\\n'
mkdir -p /mnt/vnd''', 1)
(stage/'etc/newfs-check.sh').write_text(script)
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', str(root/'build'/f'{image_name}-test.img'), '--size-mib', '96'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/vnd-devices.txt')))
