#!/usr/bin/env python3
"""Boot the combined GPT disk and reject damaged primary GPT metadata."""
import argparse
from pathlib import Path
import shutil
import struct
import subprocess
import sys
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('qemu', nargs='?', default='qemu-system-loongarch64')
args = parser.parse_args()
image = root/'build/efi-gpt/crypto-test.img'
common = ['--require-auto-root', '--efi-boot-root', '--require-efi-entropy', '--require-efi-ffs']
subprocess.run([sys.executable, str(root/'tools/check-user.py'), args.qemu,
    str(image), *common, '--log-prefix', 'efi-gpt'], check=True)
decoy_root = root/'build/efi-gpt/decoy-root'
decoy_root.mkdir(exist_ok=True)
(decoy_root/'bsd').write_bytes(b'This is deliberately not an ELF kernel.\n' * 4)
decoy = root/'build/efi-gpt/decoy.img'
subprocess.run([sys.executable, str(root/'tools/build-root-image.py'),
    '--source', str(decoy_root), '--output', str(decoy), '--size-mib', '8'], check=True)
subprocess.run([sys.executable, str(root/'tools/check-user.py'), args.qemu,
    str(image), *common, '--preceding-disk', str(decoy),
    '--log-prefix', 'efi-gpt-reordered'], check=True)
with image.open('rb') as stream:
    stream.seek(512 + 72)
    table = struct.unpack('<Q', stream.read(8))[0]
# Boot the negative tests from a separate valid ESP. EDK2 cannot boot a
# read-only disk when its primary GPT needs repair; the loader must still
# inspect the damaged root through the raw block-I/O handle.
loader_disk = root/'build/efi-gpt/loader-only.img'
shutil.copyfile(image, loader_disk)
with loader_disk.open('r+b') as stream:
    stream.seek(table * 512 + 128 + 32)
    first, last = struct.unpack('<QQ', stream.read(16))
    stream.seek(first * 512)
    remaining = (last - first + 1) * 512
    while remaining:
        count = min(remaining, 1024 * 1024)
        stream.write(bytes(count))
        remaining -= count
negative = ['--efi-media', str(loader_disk), '--require-efi-ffs', '--disk-readonly']
for name, offset in [('header-crc', 512 + 16), ('array-crc', table * 512 + 128 + 56)]:
    damaged = root/'build/efi-gpt'/f'{name}.img'
    shutil.copyfile(image, damaged)
    with damaged.open('r+b') as stream:
        stream.seek(offset)
        value = stream.read(1)[0]
        stream.seek(offset)
        stream.write(bytes([value ^ 1]))
    prefix = 'efi-gpt-'+name
    with (root/'build'/f'{prefix}-validation.log').open('wb') as log:
        result = subprocess.run([sys.executable, str(root/'tools/check-user.py'),
            args.qemu, str(damaged), *negative, '--log-prefix', prefix],
            stdout=log, stderr=subprocess.STDOUT)
    console = (root/'build'/f'{prefix}-test.log').read_bytes()
    assert result.returncode != 0, 'damaged GPT unexpectedly booted'
    assert b'EFI_GPT_REJECTED:' in console, 'loader did not reject GPT metadata'
    assert b'EFI_LOADER_FAILED:' in console, 'firmware did not reach loader rejection'
    assert b'EFI_FFS_KERNEL:' not in console and b'EFI_KERNEL_LOADED:' not in console
    assert b'OpenBSD/loongarch64: entered linked kernel' not in console
    print('PASS: loader rejected damaged GPT '+name, flush=True)
print('EFI_GPT_OK: single-disk boot and both primary GPT checksum rejection checks')
