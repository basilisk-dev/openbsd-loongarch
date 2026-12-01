#!/usr/bin/env python3
"""Boot the second disk on one virtio SCSI controller by its EFI disk identity."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('qemu', nargs='?', default='qemu-system-loongarch64')
parser.add_argument('--image', type=Path, default=root/'build/efi-gpt2/crypto-test.img')
args = parser.parse_args()

with tempfile.TemporaryDirectory(prefix='vioscsi-decoy-', dir=root/'build') as tmp:
    stage = Path(tmp)/'root'
    stage.mkdir()
    (stage/'bsd').write_bytes(b'This first SCSI disk is not the boot disk.\n' * 4)
    decoy = Path(tmp)/'decoy.img'
    subprocess.run([sys.executable, str(root/'tools/build-root-image.py'),
        '--source', str(stage), '--output', str(decoy), '--size-mib', '8'], check=True)
    subprocess.run([sys.executable, str(root/'tools/check-user.py'), args.qemu,
        str(args.image), '--disk-device', 'vioscsi', '--preceding-disk', str(decoy),
        '--efi-boot-root', '--require-efi-ffs', '--require-efi-ffs-version', '2',
        '--require-auto-root', '--require-efi-entropy', '--require-root-fsck',
        '--log-prefix', 'vioscsi-efi-reordered'], check=True)
print('VIOSCSI_ROOT_OK: EFI selected the second SCSI disk and booted its FFS2 root')
