#!/usr/bin/env python3
"""Build a single-disk GPT/EFI/FFS boot fixture, not installation media."""
import argparse
import functools
import operator
import os
from pathlib import Path
import shutil
import struct
import subprocess
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--gpt-image', type=Path, default=root/'build/gpt-newfs-result.img')
args = parser.parse_args()
out = root/'build/efi-gpt'
out.mkdir(exist_ok=True)
stage = out/'root'
if stage.exists(): shutil.rmtree(stage)
shutil.copytree(root/'build/crypto-test-root', stage, symlinks=True)
shutil.copy2(root/'build/kernel/BRINGUP/bsd', stage/'bsd')
ffs = out/'root.ffs'
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(ffs), '--size-mib', '63'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/init-devices.txt')))
image = out/'crypto-test.img'
subprocess.run(['python3', str(root/'tools/build-efi-kernel-media.py'),
    '--image', str(args.gpt_image), '--output', str(image)], check=True)
with image.open('r+b') as disk:
    sectors = image.stat().st_size // 512
    disk.seek(512 + 72)
    table = struct.unpack('<Q', disk.read(8))[0]
    disk.seek(table * 512)
    entries = disk.read(256)
    esp = struct.unpack_from('<Q', entries, 32)[0]
    assert entries[128:144].hex() == 'a0c74c82a836e311890a952519ad3f61'
    start, end = struct.unpack_from('<QQ', entries, 128 + 32)
    assert ffs.stat().st_size <= (end - start + 1) * 512
    with ffs.open('rb') as source:
        disk.seek(start * 512)
        shutil.copyfileobj(source, disk)
    disk.seek((start + 1) * 512)
    label = bytearray(disk.read(512))
    assert struct.unpack_from('<I', label)[0] == 0x82564557
    for offset in (44, 56, 60): struct.pack_into('<I', label, offset, sectors)
    struct.pack_into('<II', label, 80, start, end + 1)  # usable bounds
    struct.pack_into('<I', label, 148 + 4, start)      # partition a absolute offset
    struct.pack_into('<I', label, 148 + 32, sectors) # raw partition c spans disk
    nparts = struct.unpack_from('<H', label, 138)[0]
    struct.pack_into('<H', label, 136, 0)
    size = 148 + 16 * nparts
    checksum = functools.reduce(operator.xor, struct.unpack('<'+'H'*(size//2), label[:size]), 0)
    struct.pack_into('<H', label, 136, checksum)
    disk.seek((start + 1) * 512)
    disk.write(label)
subprocess.run(['mdel', '-i', f'{image}@@{esp*512}', '::/bsd.elf'], check=True)
print(image)
