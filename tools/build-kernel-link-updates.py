#!/usr/bin/env python3
"""Retry the native kernel link while retaining compiled guest objects."""
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
stage = root/'build/kernel-link-updates'
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()
shutil.copy2(root/'port/sys/arch/loongarch64/conf/kern.ldscript', stage/'kern.ldscript')
subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'llvm-size'),
    str(root/'build/native-llvm/bin/llvm-size')], check=True)
(stage/'check.sh').write_text('''#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/kernel-mk.conf
trap 'status=$?; sync; if test "$status" -ne 0; then printf "NATIVE_KERNEL_BUILD_FAILED: status %s\\n" "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 3145728
cp -p /mnt/llvm-size /usr/bin/llvm-size
cp -p /mnt/kern.ldscript /usr/src/sys/arch/loongarch64/conf/kern.ldscript
cd /usr/obj/kernel-native
cp /mnt/kern.ldscript ld.script
rm -f bsd
# Override the link command without touching Makefile or invalidating every object.
make -j 2 SYSTEM_LD='ld -m elf64loongarch -nopie --no-relax -T ld.script -o bsd ${SYSTEM_OBJ} vers.o' SIZE=/usr/bin/llvm-size bsd
make -q bsd
nm bsd > kernel-symbols
grep ' kernel_entry_pa$' kernel-symbols
grep ' main$' kernel-symbols
/usr/bin/llvm-size bsd
cp bsd /bsd.native
sync
printf 'NATIVE_KERNEL_BUILD_OK: native objects linked without PIE and checked with release llvm-size\\n'
''')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(root/'build/kernel-link-updates.img'), '--size-mib', '32'], check=True)
