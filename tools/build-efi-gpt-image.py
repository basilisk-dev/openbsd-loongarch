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
parser.add_argument('--loader', type=Path, default=root/'build/efi-loader/BOOTLOONGARCH64.EFI')
parser.add_argument('--preserve-esp', action='store_true',
    help='retain the source GPT ESP byte-for-byte, including its installed loader')
parser.add_argument('--kernel', type=Path, default=root/'build/kernel/BRINGUP/bsd')
parser.add_argument('--ffs-version', type=int, choices=(1, 2), default=1)
inputs = parser.add_mutually_exclusive_group()
inputs.add_argument('--gpt-image', type=Path, default=root/'build/gpt-newfs-result.img')
inputs.add_argument('--media-template', type=Path,
    help='copy an existing GPT disk instead of extracting /nested.img')
parser.add_argument('--multiuser-crypto', action='store_true',
    help='run filesystem and crypto checks from rc with the default multiuser loader')
parser.add_argument('--output-dir', type=Path, help='independent fixture directory')
args = parser.parse_args()
out = args.output_dir or root/'build'/('efi-gpt2' if args.ffs_version == 2 else 'efi-gpt')
out.mkdir(parents=True, exist_ok=True)
stage = out/'root'
if stage.exists(): shutil.rmtree(stage)
shutil.copytree(root/'build/crypto-test-root', stage, symlinks=True)
shutil.copy2(args.kernel, stage/'bsd')
if args.multiuser_crypto:
    (stage/'etc').mkdir(exist_ok=True)
    rc = stage/'etc/rc'
    rc.write_text('#!/bin/sh\nset -e\necho EFI_MULTIUSER_CRYPTO_START\n'
                  '/sbin/fsck_ffs -fn /dev/rsd0a\n'
                  '/bin/crypto-static\n/bin/crypto-shared\nexec /sbin/halt -pq\n')
    rc.chmod(0o755)
subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'sbin/fsck_ffs'),
    str(root/'build/base-programs/fsck_ffs/fsck_ffs')], check=True)
manifest = out/'devices.txt'
manifest.write_text((root/'build/init-devices.txt').read_text() +
    'dev/rsd0a c 600 13 0\ndev/rsd1a c 600 13 64\n'
    'dev/sd0a b 600 4 0\ndev/sd1a b 600 4 64\n')
for name in ('rsd0a', 'rsd1a', 'sd0a', 'sd1a'): (stage/'dev'/name).touch()
ffs = out/'root.ffs'
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(ffs), '--size-mib', '63', '--ffs-version', str(args.ffs_version)], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(manifest)))
image = out/'crypto-test.img'
if args.media_template and args.media_template.resolve() == image.resolve():
    parser.error('output must differ from the media template')
if args.preserve_esp and args.media_template:
    shutil.copyfile(args.media_template, image)
elif args.preserve_esp:
    with image.open('wb') as stream:
        subprocess.run([str(root/'build/host/ffs-cat'), str(args.gpt_image),
            '/nested.img'], stdout=stream, check=True)
else:
    subprocess.run(['python3', str(root/'tools/build-efi-kernel-media.py'),
        *(['--media-template', str(args.media_template)] if args.media_template else
          ['--image', str(args.gpt_image)]),
        '--output', str(image), '--kernel', str(args.kernel), '--loader', str(args.loader)], check=True)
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
if not args.preserve_esp:
    subprocess.run(['mdel', '-i', f'{image}@@{esp*512}', '::/bsd.elf'], check=True)
print(image)
