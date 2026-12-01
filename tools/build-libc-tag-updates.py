#!/usr/bin/env python3
"""Repair tag generation in a retained native libc build and recheck its clients."""
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
stage = root/'build/libc-tag-updates'
if stage.exists(): shutil.rmtree(stage)
stage.mkdir()
shutil.copy2(root/'build/base-programs/grep/grep', stage/'grep')
(stage/'check.sh').write_text('''#!/bin/sh
set -eu
PATH=/tmp/native-tools/usr/bin:/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/toolchain-mk.conf
cp -p /mnt/grep /usr/bin/grep
ln -sf grep /usr/bin/egrep
cd /usr/src/lib/libc
rm -f "$(make -V .OBJDIR)/tags"
make tags
make DESTDIR=/tmp/native-tools beforeinstall
awk '$1 == "setjmp" && $2 ~ /loongarch64\\/gen\\/setjmp.S$/ { found=1 } END { exit !found }' /tmp/native-tools/var/db/libc.tags
awk '$1 == "sigsetjmp" && $2 ~ /loongarch64\\/gen\\/sigsetjmp.S$/ { found=1 } END { exit !found }' /tmp/native-tools/var/db/libc.tags
printf 'NATIVE_LIBC_TAGS_OK: regenerated installed tags include architecture assembly\\n'
/tmp/native-libc-sdk
/tmp/native-libc-loaded
/tmp/native-libc-static-sdk
/tmp/native-libc-static-check
sync
printf 'NATIVE_LIBC_OK: installed tags repaired; shared/static clients revalidated\\n'
''')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(root/'build/libc-tag-updates.img'), '--size-mib', '16'], check=True)
