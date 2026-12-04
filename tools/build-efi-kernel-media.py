#!/usr/bin/env python3
"""Install the development EFI loader and kernel into a copied test ESP."""
import argparse
from pathlib import Path
import struct
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--loader', type=Path, default=root/'build/efi-loader/BOOTLOONGARCH64.EFI')
inputs = parser.add_mutually_exclusive_group()
inputs.add_argument('--media-template', type=Path, help='copy an existing GPT/FAT boot medium instead of extracting /nested.img')
inputs.add_argument('--image', type=Path, default=root/'build/gpt-newfs-result.img')
parser.add_argument('--kernel', type=Path, default=root/'build/kernel/BRINGUP/bsd')
parser.add_argument('--output', type=Path, default=root/'build/efi-kernel-media.img')
parser.add_argument('--single-user', action='store_true', help='install the test-only -s launcher in front of the loader')
args = parser.parse_args()
if args.media_template:
    if args.media_template.resolve() == args.output.resolve():
        parser.error('output must differ from the media template')
    shutil.copyfile(args.media_template, args.output)
else:
    with args.output.open('wb') as stream:
        subprocess.run([str(root/'build/host/ffs-cat'), str(args.image), '/nested.img'],
            stdout=stream, check=True)
with args.output.open('rb') as stream:
    stream.seek(512)
    header = stream.read(512)
    assert header[:8] == b'EFI PART'
    table = struct.unpack_from('<Q', header, 72)[0]
    stream.seek(table * 512)
    entry = stream.read(128)
    offset = struct.unpack_from('<Q', entry, 32)[0] * 512
files = [(args.loader, '::/EFI/BOOT/LOADER.EFI' if args.single_user else
          '::/EFI/BOOT/BOOTLOONGARCH64.EFI'), (args.kernel, '::/bsd.elf')]
if args.single_user:
    files.append((root/'build/single-user-efi-launcher/BOOTLOONGARCH64.EFI',
                  '::/EFI/BOOT/BOOTLOONGARCH64.EFI'))
for source, destination in files:
    subprocess.run(['mcopy', '-o', '-i', f'{args.output}@@{offset}', str(source), destination], check=True)
print(args.output)
