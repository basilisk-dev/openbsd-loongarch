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
parser.add_argument('--installer-md', action='store_true', help='exercise LoongArch installer disk setup hooks')
args = parser.parse_args()
stage = root/('build/installer-md-test-root' if args.installer_md else 'build/installboot-test-root')
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/gpt-newfs-test-root', stage, symlinks=True)
with (stage/'nested.img').open('wb') as stream:
    subprocess.run([str(root/'build/host/ffs-cat'), str(args.gpt_image),
        '/nested.img'], stdout=stream, check=True)
subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'sbin/installboot'),
    str(root/'build/base-programs/installboot/installboot')], check=True)
(stage/'tmp').mkdir(exist_ok=True)
(stage/'dev/diskmap').touch()
manifest = root/'build/installboot-devices.txt'
manifest.write_text((root/'build/gpt-newfs-devices.txt').read_text() +
    'dev/diskmap c 600 90 0\n')
(stage/'usr/mdec').mkdir(parents=True, exist_ok=True)
shutil.copy2(args.loader, stage/'usr/mdec/BOOTLOONGARCH64.EFI')
(stage/'etc/installboot-check.sh').write_text('''#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
trap 'status=$?; if test "$status" -ne 0; then printf "INSTALLBOOT_FAILED: %s\\n" "$status"; /sbin/halt -p; fi' EXIT
mount -u -w /
vnconfig vnd0 /nested.img
mkdir -p /mnt/efi
mount -t msdos /dev/vnd0i /mnt/efi
cp /usr/mdec/BOOTLOONGARCH64.EFI /mnt/efi/before-format
umount /mnt/efi
# A failed formatter must be visible to installer callers.
mv /dev/diskmap /dev/diskmap.saved
if installboot -p -v vnd0; then
    printf 'INSTALLBOOT_FAILED: preparation hid a formatter failure\\n'
    exit 1
fi
mv /dev/diskmap.saved /dev/diskmap
printf 'INSTALLBOOT_ERROR_OK: formatter failure returned nonzero\\n'
installboot -p -v vnd0
installboot -v vnd0
mkdir -p /mnt/efi
mount -r -t msdos /dev/vnd0i /mnt/efi
test ! -e /mnt/efi/before-format
cmp /usr/mdec/BOOTLOONGARCH64.EFI /mnt/efi/efi/boot/bootloongarch64.efi
umount /mnt/efi
vnconfig -u vnd0
printf 'INSTALLBOOT_OK: release EFI installer formatted GPT ESP and installed the LoongArch loader\\n'
/sbin/halt -p
''')
if args.installer_md:
    (root/'build/installer-md').mkdir(exist_ok=True)
    shutil.copy2(root/'port/distrib/loongarch64/ramdisk/install.md', stage/'etc/install.md')
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'sbin/sysctl'),
        str(root/'build/base-programs/sysctl/sysctl')], check=True)
    script = (stage/'etc/installboot-check.sh').read_text()
    script = script.replace('vnconfig vnd0 /nested.img', """vnconfig vnd0 /nested.img
. /etc/install.md
ROOTDISK=vnd0
mkdir -p /tmp/i
disklabel_autolayout() {
    print -r -- '/ *' | disklabel -wAT- "$1" || return
    print -r -- 'layout written' > "$2"
}
ask() { resp=whole; }
CSPEED=12345
md_consoleinfo
test "$CSPEED" = 115200
test "$CTTY" = console
test "$MDBOOTSR" = n""")
    script = script.replace('if installboot -p -v vnd0; then', 'if md_prep_disklabel vnd0; then')
    script = script.replace('installboot -p -v vnd0\ninstallboot -v vnd0', """md_prep_disklabel vnd0
mkdir -p /mnt/usr/mdec
cp /usr/mdec/BOOTLOONGARCH64.EFI /mnt/usr/mdec/
md_installboot vnd0
printf 'INSTALLER_MD_OK: GPT preparation, formatter failure, EFI install and serial defaults\\n'""")
    (stage/'etc/installboot-check.sh').write_text(script)
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(root/('build/installer-md/installboot-test.img' if args.installer_md else 'build/installboot-test.img')), '--size-mib', '256'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(manifest)))
