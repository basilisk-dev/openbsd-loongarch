#!/usr/bin/env python3
"""Extract a guest-built EFI loader and boot it from a combined GPT/FFS2 disk."""
import argparse
import hashlib
import re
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
kernels = parser.add_mutually_exclusive_group()
kernels.add_argument('--kernel', type=Path, default=root/'build/kernel/BRINGUP/bsd')
kernels.add_argument('--kernel-image', type=Path, help='extract /bsd.native from a completed native kernel build')
parser.add_argument('--kernel-build-log', type=Path, help='successful build log for --kernel-image')
parser.add_argument('--log-prefix', default='native-efi-boot')
parser.add_argument('--storage', action='store_true', help='also validate EFI networking and six storage controllers')
parser.add_argument('--extract-only', action='store_true',
    help='validate the completed native build and extract its loader without creating boot media')
parser.add_argument('--output-loader', type=Path, default=root/'build/BOOTLOONGARCH64.native.EFI')
args = parser.parse_args()
if bool(args.kernel_image) != bool(args.kernel_build_log):
    parser.error('--kernel-image and --kernel-build-log must be supplied together')
if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', args.log_prefix):
    parser.error('--log-prefix must be a filename prefix')
if args.kernel_image:
    console = args.kernel_build_log.read_bytes()
    for marker in (b'NATIVE_KERNEL_BUILD_OK:', b'syncing disks... done', b'Attempting to power down...'):
        if marker not in console:
            raise SystemExit('native kernel build has not completed: missing ' + marker.decode())
    if b'NATIVE_KERNEL_BUILD_FAILED:' in console or b'panic:' in console:
        raise SystemExit('native kernel build log contains a failure')
    kernel = root/'build/bsd.native-efi'
    temporary = kernel.with_suffix('.tmp')
    with temporary.open('wb') as stream:
        subprocess.run([str(root/'build/host/ffs-cat'), str(args.kernel_image),
            '/bsd.native'], stdout=stream, check=True)
    with temporary.open('rb') as stream:
        header = stream.read(64)
    if (len(header) != 64 or header[:7] != b'\x7fELF\x02\x01\x01'
            or struct.unpack_from('<HH', header, 16) != (2, 258)):
        raise SystemExit('native kernel is not a LoongArch ELF64 executable')
    temporary.replace(kernel)
    args.kernel = kernel
    print('Native EFI kernel SHA256:', hashlib.sha256(kernel.read_bytes()).hexdigest(), flush=True)
console = args.build_log.read_bytes()
for marker in (b'NATIVE_EFI_BUILD_OK:', b'NATIVE_EFI_SYMBOLS_OK:', b'syncing disks... done', b'Attempting to power down...'):
    assert marker in console, 'native EFI build has not completed'
assert b'NATIVE_EFI_FAILED:' not in console and b'panic:' not in console
loader = args.output_loader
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
if args.extract_only:
    print('NATIVE_EFI_EXTRACT_OK:', loader)
    sys.exit(0)
subprocess.run([sys.executable, str(root/'tools/build-efi-gpt-image.py'),
    '--gpt-image', str(args.gpt_image), '--loader', str(loader),
    '--kernel', str(args.kernel), '--ffs-version', '2'], check=True)
subprocess.run([sys.executable, str(root/'tools/check-user.py'), args.qemu,
    str(root/'build/efi-gpt2/crypto-test.img'), '--efi-boot-root',
    '--require-efi-ffs', '--require-efi-ffs-version', '2', '--require-efi-entropy',
    '--require-auto-root', '--require-root-fsck', '--log-prefix', args.log_prefix], check=True)
print('NATIVE_EFI_BOOT_OK: guest-built installed EFI loader booted FFS2 and userland')

if args.storage:
    media = root/'build'/f'{args.log_prefix}-media.img'
    subprocess.run([sys.executable, str(root/'tools/build-efi-kernel-media.py'),
        '--image', str(args.gpt_image), '--loader', str(loader),
        '--kernel', str(args.kernel), '--output', str(media)], check=True)
    subprocess.run([sys.executable, str(root/'tools/check-efi-kernel.py'), args.qemu,
        '--media', str(media), '--storage', '--log-prefix', args.log_prefix+'-devices'], check=True)
if args.kernel_image:
    print('NATIVE_EFI_CHAIN_OK: guest-built loader and kernel passed EFI boot validation')
