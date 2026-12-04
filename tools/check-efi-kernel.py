#!/usr/bin/env python3
"""Check firmware-loaded kernel networking and persistent storage on QEMU virt."""
import argparse
from pathlib import Path
import re
import subprocess
import sys

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('qemu', nargs='?', default='qemu-system-loongarch64')
parser.add_argument('--media', type=Path, default=root/'build/efi-kernel-media.img')
parser.add_argument('--storage', action='store_true', help='include selected storage controller configurations')
parser.add_argument('--controllers', nargs='+', choices=('virtio','vioscsi','ahci','nvme','usb3','usb2','ohci','uhci'),
    default=('virtio','vioscsi','ahci','nvme','usb3','usb2'))
parser.add_argument('--nics', nargs='+', choices=('virtio','e1000e','rtl8139'), default=('virtio',))
parser.add_argument('--skip-crypto', action='store_true', help='run only the selected device checks')
parser.add_argument('--log-prefix', default='efi-platform')
parser.add_argument('--cpus', type=int, choices=(1,2,4), default=1)
parser.add_argument('--kernel-irqchip', choices=('on','off'), default='on')
args = parser.parse_args()
if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', args.log_prefix):
    parser.error('--log-prefix must be a filename prefix')
common = ['--efi-media', str(args.media.resolve()), '--require-efi-entropy',
          '--cpus', str(args.cpus), '--kernel-irqchip', args.kernel_irqchip]

def check(tool, suffix, *options):
    subprocess.run([sys.executable, str(root/'tools'/tool), args.qemu,
        *options, *common, '--log-prefix', args.log_prefix+'-'+suffix], check=True)

if not args.skip_crypto:
    check('check-user.py', 'crypto', str(root/'build/crypto-test.img'))
for nic in args.nics:
    for family in ('ipv4', 'ipv6'):
        suffix = family if nic == 'virtio' else nic+'-'+family
        check('check-network.py', suffix, '--require-interrupt', 'msix',
            '--nic-device', nic, *(['--network-ipv6'] if family == 'ipv6' else []))
print('EFI_NETWORK_OK: selected NICs passed IPv4 and IPv6 TCP:', ','.join(args.nics), flush=True)

if args.storage:
    for name, device, interrupt, extra in (
            ('virtio', 'virtio', 'msix', []),
            ('vioscsi', 'vioscsi', 'msix', []),
            ('ahci', 'ahci', 'msi', []),
            ('nvme', 'nvme', 'msix', []),
            ('usb3', 'usb', 'msix', []),
            ('usb2', 'usb', 'msix', ['--usb2']),
            ('ohci', 'usb', 'intx', ['--usb-controller', 'ohci']),
            ('uhci', 'usb', 'intx', ['--usb-controller', 'uhci'])):
        if name not in args.controllers:
            continue
        saved = root/'build'/f'{args.log_prefix}-{name}-written.img'
        for phase in ('audit', 'write', 'read'):
            disk = saved if phase == 'read' else root/'build/storage-test.img'
            check('check-user.py', name+'-'+phase, str(disk),
                '--disk-device', device, '--storage-phase', phase,
                '--require-interrupt', interrupt, *extra,
                *(['--save-image', str(saved)] if phase == 'write' else []))
    print('EFI_STORAGE_OK: FFS audit, write and reboot/read:', ','.join(args.controllers), flush=True)
