#!/usr/bin/env python3
"""Build the unmodified release futex regression for the LoongArch guest."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
stage = root/'build/futex-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/storage-test-root', stage, symlinks=True)
(stage/'tmp').mkdir(exist_ok=True)
subprocess.run([str(root/'build/cross-sdk/bin/loongarch64-openbsd-clang'),
    '-O2', '-Wall', '-pthread',
    str(root/'upstream/openbsd-8.0/regress/sys/kern/futex/futex.c'),
    '-o', str(stage/'bin/futex-regress')], check=True)
(stage/'etc/futex-check.sh').write_text('''#!/bin/sh
set -eu
trap 'status=$?; if test "$status" -ne 0; then printf "FUTEX_REGRESS_FAILED: %s\\n" "$status"; /sbin/halt -p; fi' EXIT
/sbin/mount -u -w /
/bin/futex-regress
printf 'FUTEX_REGRESS_OK: release thread, signal and process-shared futex tests\\n'
/sbin/halt -p
''')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(root/'build/futex-test.img')], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
