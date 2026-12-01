#!/usr/bin/env python3
"""Install EFI boot code in OpenBSD, independently verify it, then boot it."""
import argparse
import hashlib
from pathlib import Path
import struct
import subprocess
import sys
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('qemu', nargs='?', default='qemu-system-loongarch64')
parser.add_argument('--gpt-image', type=Path, default=root/'build/gpt-newfs-result.img')
parser.add_argument('--loader', type=Path, default=root/'build/efi-loader/BOOTLOONGARCH64.EFI')
parser.add_argument('--kernel', type=Path, default=root/'build/kernel/BRINGUP/bsd')
args = parser.parse_args()

def run(tool, *options):
    subprocess.run([sys.executable, str(root/'tools'/tool), *map(str, options)], check=True)

run('build-installboot-image.py', '--gpt-image', args.gpt_image, '--loader', args.loader)
saved = root/'build/installboot-result.img'
run('check-user.py', args.qemu, root/'build/installboot-test.img',
    '--kernel', args.kernel, '--save-image', saved, '--log-prefix', 'installboot-install')
disk = root/'build/installboot-gpt.img'
with disk.open('wb') as stream:
    subprocess.run([str(root/'build/host/ffs-cat'), str(saved), '/nested.img'], stdout=stream, check=True)
with disk.open('rb') as stream:
    stream.seek(512)
    header = stream.read(512)
    assert header[:8] == b'EFI PART'
    stream.seek(struct.unpack_from('<Q', header, 72)[0]*512)
    entry = stream.read(128)
    start, end = struct.unpack_from('<QQ', entry, 32)
    assert start <= end < disk.stat().st_size//512
    stream.seek(start*512)
    esp = stream.read((end-start+1)*512)
for directory in ('boot', 'openbsd'):
    installed = root/'build'/f'installboot-{directory}.EFI'
    subprocess.run(['mcopy', '-o', '-i', f'{disk}@@{start*512}',
        f'::/efi/{directory}/bootloongarch64.efi', str(installed)], check=True)
    assert installed.read_bytes() == args.loader.read_bytes(), 'installed loader differs'
print('INSTALLBOOT_HOST_OK: both installed EFI files match source', flush=True)
run('build-efi-gpt-image.py', '--gpt-image', saved, '--preserve-esp',
    '--ffs-version', '2', '--kernel', args.kernel)
boot_disk = root/'build/efi-gpt2/crypto-test.img'
with boot_disk.open('rb') as stream:
    stream.seek(start*512)
    assert stream.read(len(esp)) == esp, 'ESP changed after installation'
print('INSTALLBOOT_ESP_SHA256:', hashlib.sha256(esp).hexdigest(), flush=True)
run('check-user.py', args.qemu, boot_disk, '--efi-boot-root', '--require-efi-ffs',
    '--require-efi-ffs-version', '2', '--require-auto-root', '--require-efi-entropy',
    '--require-root-fsck', '--log-prefix', 'installboot-boot')
print('INSTALLBOOT_BOOT_OK: guest installation, host verification and FFS2 boot passed')
