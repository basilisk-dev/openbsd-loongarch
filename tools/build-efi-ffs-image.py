#!/usr/bin/env python3
"""Stage a /bsd FFS root and an ESP containing only the EFI loader."""
import argparse
from pathlib import Path
import os
import shutil
import struct
import subprocess
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--gpt-image', type=Path, default=root/'build/gpt-newfs-result.img')
args = parser.parse_args()
out = root/'build/efi-ffs'
out.mkdir(exist_ok=True)
stage = out/'root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/crypto-test-root', stage, symlinks=True)
shutil.copy2(root/'build/kernel/BRINGUP/bsd', stage/'bsd')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(out/'crypto-test.img'), '--size-mib', '96'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/init-devices.txt')))
media = out/'efi-media.img'
subprocess.run(['python3', str(root/'tools/build-efi-kernel-media.py'),
    '--image', str(args.gpt_image), '--output', str(media)], check=True)
with media.open('rb') as stream:
    stream.seek(512 + 72)
    table = struct.unpack('<Q', stream.read(8))[0]
    stream.seek(table * 512 + 32)
    offset = struct.unpack('<Q', stream.read(8))[0] * 512
subprocess.run(['mdel', '-i', f'{media}@@{offset}', '::/bsd.elf'], check=True)
print('FFS root:', out/'crypto-test.img')
print('Loader-only ESP:', media)
