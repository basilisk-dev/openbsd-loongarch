#!/usr/bin/env python3
"""Extract a guest-built EFI loader and boot it from a combined GPT/FFS2 disk."""
import argparse
import hashlib
from pathlib import Path
import struct
import subprocess
import sys
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('qemu', nargs='?', default='qemu-system-loongarch64')
parser.add_argument('--image', type=Path, default=root/'build/native-efi.img')
parser.add_argument('--build-log', type=Path, default=root/'build/native-efi-test.log')
parser.add_argument('--gpt-image', type=Path, default=root/'build/gpt-newfs-result.img')
parser.add_argument('--kernel', type=Path, default=root/'build/kernel/BRINGUP/bsd')
args = parser.parse_args()
console = args.build_log.read_bytes()
for marker in (b'NATIVE_EFI_BUILD_OK:', b'NATIVE_EFI_SYMBOLS_OK:', b'syncing disks... done', b'Attempting to power down...'):
    assert marker in console, 'native EFI build has not completed'
assert b'NATIVE_EFI_FAILED:' not in console and b'panic:' not in console
loader = root/'build/BOOTLOONGARCH64.native.EFI'
with loader.open('wb') as stream:
    subprocess.run([str(root/'build/host/ffs-cat'), str(args.image),
        '/usr/mdec/BOOTLOONGARCH64.EFI'], stdout=stream, check=True)
image = loader.read_bytes()
assert image[:2] == b'MZ'
pe = struct.unpack_from('<I', image, 60)[0]
assert image[pe:pe+4] == b'PE\0\0'
assert struct.unpack_from('<H', image, pe+4)[0] == 0x6264
assert struct.unpack_from('<H', image, pe+24)[0] == 0x20b
assert struct.unpack_from('<H', image, pe+24+68)[0] == 10
print('Native EFI loader SHA256:', hashlib.sha256(image).hexdigest(), flush=True)
subprocess.run([sys.executable, str(root/'tools/build-efi-gpt-image.py'),
    '--gpt-image', str(args.gpt_image), '--loader', str(loader),
    '--kernel', str(args.kernel), '--ffs-version', '2'], check=True)
subprocess.run([sys.executable, str(root/'tools/check-user.py'), args.qemu,
    str(root/'build/efi-gpt2/crypto-test.img'), '--efi-boot-root',
    '--require-efi-ffs', '--require-efi-ffs-version', '2', '--require-efi-entropy',
    '--require-auto-root', '--require-root-fsck', '--log-prefix', 'native-efi-boot'], check=True)
print('NATIVE_EFI_BOOT_OK: guest-built installed EFI loader booted FFS2 and userland')
