#!/usr/bin/env python3
"""Prepare sources and objcopy for a native BSD-make EFI loader build."""
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
stage = root/'build/native-efi-updates'
if stage.exists(): shutil.rmtree(stage)
stage.mkdir()
for directory in ('sys/arch/loongarch64/stand', 'sys/arch/loongarch64/include',
                  'sys/stand/efi/include/loongarch64'):
    shutil.copytree(root/'port'/directory, stage/directory)
subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'llvm-objcopy'),
    str(root/'build/native-llvm/bin/llvm-objcopy')], check=True)
(stage/'check.sh').write_text('''#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/kernel-mk.conf
trap 'status=$?; sync; if test "$status" -ne 0; then printf "NATIVE_EFI_FAILED: %s\\n" "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 3145728
cp -Rp /mnt/sys/. /usr/src/sys/
cp -p /mnt/llvm-objcopy /usr/bin/objcopy
mkdir -p /usr/mdec
cd /usr/src/sys/arch/loongarch64/stand
make obj
# Copied source timestamps can predate retained guest objects.
make clean
make -j 2 all
# Repeat the symbol audit even when an incremental build is already current.
cd efiboot
nm -u "$(make -V .OBJDIR)/BOOTLOONGARCH64.elf" > /tmp/efi-undefined
test ! -s /tmp/efi-undefined
printf 'NATIVE_EFI_SYMBOLS_OK: installed candidate has no undefined symbols\\n'
cd ..
make install
test -s /usr/mdec/BOOTLOONGARCH64.EFI
sync
printf 'NATIVE_EFI_BUILD_OK: BSD make built and installed BOOTLOONGARCH64.EFI\\n'
''')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(root/'build/native-efi-updates.img'), '--size-mib', '64'], check=True)
