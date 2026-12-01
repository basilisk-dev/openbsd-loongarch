#!/usr/bin/env python3
"""Stage installboot with a disposable guest-created GPT/ESP disk."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--gpt-image', type=Path, default=root/'build/gpt-newfs-result.img')
parser.add_argument('--loader', type=Path, default=root/'build/BOOTLOONGARCH64.native.EFI')
args = parser.parse_args()
stage = root/'build/installboot-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/gpt-newfs-test-root', stage, symlinks=True)
with (stage/'nested.img').open('wb') as stream:
    subprocess.run([str(root/'build/host/ffs-cat'), str(args.gpt_image),
        '/nested.img'], stdout=stream, check=True)
subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'sbin/installboot'),
    str(root/'build/base-programs/installboot/installboot')], check=True)
(stage/'tmp').mkdir(exist_ok=True)
(stage/'usr/mdec').mkdir(parents=True, exist_ok=True)
shutil.copy2(args.loader, stage/'usr/mdec/BOOTLOONGARCH64.EFI')
(stage/'etc/installboot-check.sh').write_text('''#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
trap 'status=$?; if test "$status" -ne 0; then printf "INSTALLBOOT_FAILED: %s\\n" "$status"; /sbin/halt -p; fi' EXIT
mount -u -w /
vnconfig vnd0 /nested.img
installboot -v vnd0
mkdir -p /mnt/efi
mount -r -t msdos /dev/vnd0i /mnt/efi
cmp /usr/mdec/BOOTLOONGARCH64.EFI /mnt/efi/efi/boot/bootloongarch64.efi
umount /mnt/efi
vnconfig -u vnd0
printf 'INSTALLBOOT_OK: release EFI installer copied the LoongArch loader to GPT ESP\\n'
/sbin/halt -p
''')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(root/'build/installboot-test.img'), '--size-mib', '256'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/gpt-newfs-devices.txt')))
