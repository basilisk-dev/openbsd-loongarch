#!/usr/bin/env python3
"""Install the development EFI loader and kernel into a copied test ESP."""
import argparse
from pathlib import Path
import struct
import subprocess
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--loader', type=Path, default=root/'build/efi-loader/BOOTLOONGARCH64.EFI')
parser.add_argument('--image', type=Path, default=root/'build/gpt-newfs-result.img')
parser.add_argument('--kernel', type=Path, default=root/'build/kernel/BRINGUP/bsd')
parser.add_argument('--output', type=Path, default=root/'build/efi-kernel-media.img')
args = parser.parse_args()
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
for source, destination in ((args.loader,
        '::/EFI/BOOT/BOOTLOONGARCH64.EFI'), (args.kernel, '::/bsd.elf')):
    subprocess.run(['mcopy', '-o', '-i', f'{args.output}@@{offset}', str(source), destination], check=True)
print(args.output)
