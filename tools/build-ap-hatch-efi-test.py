#!/usr/bin/env python3
"""Assemble EFI secondary-entry media and an automatic crypto root fixture."""
from pathlib import Path
import argparse
import os
import shutil
import struct
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--template', type=Path, default=root/'build/efi-kernel-media.img')
parser.add_argument('--loader', type=Path, default=root/'build/BOOTLOONGARCH64.symbols.native.EFI')
args = parser.parse_args()
out = root/'build/ap-hatch-efi'
out.mkdir(exist_ok=True)
media = out/'efi.img'
shutil.copyfile(args.template, media)
with media.open('rb') as stream:
    stream.seek(512)
    header = stream.read(512)
    assert header[:8] == b'EFI PART'
    stream.seek(struct.unpack_from('<Q', header, 72)[0] * 512)
    entry = stream.read(128)
    offset = struct.unpack_from('<Q', entry, 32)[0] * 512
for source, destination in ((args.loader, '::/EFI/BOOT/BOOTLOONGARCH64.EFI'),
        (root/'build/kernel/BRINGUP/bsd', '::/bsd.elf')):
    subprocess.run(['mcopy', '-o', '-i', f'{media}@@{offset}',
                    str(source), destination], check=True)
stage = out/'root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/crypto-test-root', stage, symlinks=True)
(stage/'etc').mkdir(exist_ok=True)
rc = stage/'etc/rc'
rc.write_text('#!/bin/sh\nset -e\necho EFI_MULTIUSER_CRYPTO_START\n'
              '/bin/crypto-static\n/bin/crypto-shared\nexec /sbin/halt -pq\n')
rc.chmod(0o755)
subprocess.run(['python3', str(root/'tools/build-root-image.py'),
    '--source', str(stage), '--output', str(out/'crypto-test.img'),
    '--size-mib', '64'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/init-devices.txt')))
print(out)
