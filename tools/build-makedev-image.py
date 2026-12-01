#!/usr/bin/env python3
"""Generate LoongArch MAKEDEV with release m4 and exercise it in the guest."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
stage = root/'build/makedev-test-root'
if stage.exists(): shutil.rmtree(stage)
shutil.copytree(root/'build/storage-test-root', stage, symlinks=True)
(stage/'tmp').mkdir(exist_ok=True)
source = stage/'makedev-source'
source.mkdir()
for name in ('MAKEDEV.mi', 'MAKEDEV.sub', 'MAKEDEV.common', 'MAKEDEV.man', 'MAKEDEV.mansub'):
    shutil.copy2(root/'upstream/openbsd-8.0/etc'/name, source/name)
shutil.copy2(root/'port/etc/etc.loongarch64/MAKEDEV.md', source/'MAKEDEV.md')
shutil.copy2(root/'build/bootstrap-generators/m4/m4', stage/'bin/m4')
for name in ('mknod', 'sysctl', 'pwd_mkdb'):
    shutil.copy2(root/'build/base-programs'/name/name, stage/'sbin'/name)
for name in ('group', 'master.passwd'):
    shutil.copy2(root/'upstream/openbsd-8.0/etc'/name, stage/'etc'/name)
for name in ('chgrp', 'chown'):
    (stage/'bin'/name).symlink_to('chmod')
subprocess.run([str(root/'build/cross-sdk/bin/loongarch64-openbsd-clang'),
    '-O2', '-Wall', '-Wextra', '-Werror', str(root/'bootstrap/user/makedev-check.c'),
    '-o', str(stage/'bin/makedev-check')], check=True)
(stage/'etc/makedev-check.sh').write_text('''#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
trap 'status=$?; if test "$status" -ne 0; then printf "MAKEDEV_FAILED: %s\\n" "$status"; /sbin/halt -p; fi' EXIT
mount -u -w /
pwd_mkdb -p /etc/master.passwd
cd /makedev-source
m4 -I. MAKEDEV.mi > /MAKEDEV
m4 -I. MAKEDEV.man > /MAKEDEV.8
sh -n /MAKEDEV
mkdir /makedev-nodes
cd /makedev-nodes
sh /MAKEDEV std sd0 sd1 vnd0 diskmap ptm tty00
/bin/makedev-check
/sbin/halt -p
''')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(root/'build/makedev-test.img')], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
