#!/usr/bin/env python3
"""Extract the completed in-guest kernel build and test its boot and networking."""
import argparse
from pathlib import Path
import hashlib
import re
import struct
import subprocess
import sys
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('qemu', nargs='?', default='qemu-system-loongarch64')
parser.add_argument('--image', type=Path, default=root/'build/native-kernel.img')
parser.add_argument('--build-log', type=Path, default=root/'build/kernel-native-test.log')
parser.add_argument('--release-stage', action='store_true', help='extract and validate the relinked release GENERIC kernel')
parser.add_argument('--accel', choices=('kvm', 'tcg'), default='kvm')
parser.add_argument('--storage', action='store_true',
    help='also check persistent FFS on virtio block/SCSI, AHCI, NVMe, USB 3 and USB 2')
parser.add_argument('--log-prefix', default='native-kernel', help='prefix for independent boot-check logs and saved disks')
args = parser.parse_args()
if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', args.log_prefix):
    parser.error('--log-prefix must be a filename prefix without directory separators')
prefix = args.log_prefix
qemu = args.qemu
console = args.build_log.read_bytes()
build_markers = (b'RELEASE_KERNEL_RELINK_OK:', b'RELEASE_STAGE_OK:') if args.release_stage else (b'NATIVE_KERNEL_BUILD_OK:',)
for marker in (*build_markers, b'syncing disks... done', b'Attempting to power down...'):
    if marker not in console:
        raise SystemExit('native kernel build has not completed successfully: missing ' + marker.decode())
if any(marker in console for marker in (b'NATIVE_KERNEL_BUILD_FAILED:', b'RELEASE_STAGE_FAILED:', b'panic:')):
    raise SystemExit('native kernel build log contains a failure')
output = root/('build/bsd.release' if args.release_stage else 'build/bsd.native')
temporary = output.with_suffix('.native.tmp')
with temporary.open('wb') as stream:
    subprocess.run([str(root/'build/host/ffs-cat'), str(args.image),
        '/bsd.release' if args.release_stage else '/bsd.native'], stdout=stream, check=True)
with temporary.open('rb') as stream:
    header = stream.read(64)
    if len(header) != 64 or header[:7] != b'\x7fELF\x02\x01\x01' or struct.unpack_from('<HH', header, 16) != (2, 258):
        raise SystemExit('native kernel is not a LoongArch ELF64 executable')
temporary.replace(output)
print('Native kernel SHA256:', hashlib.sha256(output.read_bytes()).hexdigest(), flush=True)
subprocess.run([sys.executable, str(root/'tools/check-user.py'), qemu,
    str(root/'build/crypto-test.img'), '--kernel', str(output),
    '--accel', args.accel, '--log-prefix', prefix+'-crypto'], check=True)
subprocess.run([sys.executable, str(root/'tools/check-network.py'), qemu,
    '--kernel', str(output), '--accel', args.accel, '--log-prefix', prefix+'-network'], check=True)
print('NATIVE_KERNEL_BOOT_OK: extracted guest-built ELF passed crypto and IPv4 TCP checks')

if args.storage:
    for name, device, interrupt, extra in (
            ('virtio', 'virtio', 'msix', []),
            ('vioscsi', 'vioscsi', 'msix', []),
            ('ahci', 'ahci', 'msi', []),
            ('nvme', 'nvme', 'msix', []),
            ('usb3', 'usb', 'msix', []),
            ('usb2', 'usb', 'msix', ['--usb2'])):
        saved = root/'build'/f'{prefix}-{name}-written.img'
        for phase in ('audit', 'write', 'read'):
            disk = saved if phase == 'read' else root/'build/storage-test.img'
            command = [sys.executable, str(root/'tools/check-user.py'), qemu,
                str(disk), '--kernel', str(output), '--disk-device', device,
                '--storage-phase', phase, '--require-interrupt', interrupt, '--accel', args.accel,
                '--log-prefix', f'{prefix}-{name}-{phase}', *extra]
            if phase == 'write':
                command += ['--save-image', str(saved)]
            subprocess.run(command, check=True)
    print('NATIVE_KERNEL_STORAGE_OK: virtio block/SCSI, AHCI, NVMe, USB 3 and USB 2 '
          'passed FFS audit, write, reboot, read and filesystem checks')
