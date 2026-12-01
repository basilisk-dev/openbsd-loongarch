#!/usr/bin/env python3
"""Build release extent regressions and boundary cases for OpenBSD execution."""
import os
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
stage = root / 'build/extent-test-root'
regress = root / 'upstream/openbsd-8.0/regress/sys/kern/extent'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root / 'build/storage-test-root', stage, symlinks=True)
(stage / 'tmp').mkdir(exist_ok=True)
generated = root / 'build/extent-regress.c'
with generated.open('w') as output:
    subprocess.run(['awk', '-f', str(regress / 'extest.awk'),
                    str(regress / 'tests')], stdout=output, check=True)
compiler = root / 'build/cross-sdk/bin/loongarch64-openbsd-clang'
for name, source, implementation in (
    ('extent-regress', generated, 'port/sys/kern/subr_extent.c'),
    ('extent-boundary', root / 'bootstrap/user/extent-boundary-check.c',
     'port/sys/kern/subr_extent.c'),
    ('extent-boundary-release', root / 'bootstrap/user/extent-boundary-check.c',
     'upstream/openbsd-8.0/sys/kern/subr_extent.c'),
):
    subprocess.run([str(compiler), '-O2', '-Wall', '-D_EXTENT_TESTING',
                    '-DDIAGNOSTIC', str(source), str(root / implementation),
                    '-o', str(stage / 'bin' / name)], check=True)
(stage / 'etc/extent-check.sh').write_text('''#!/bin/sh
set -eu
trap 'status=$?; if test "$status" -ne 0; then printf "EXTENT_REGRESS_FAILED: %s\\n" "$status"; /sbin/halt -p; fi' EXIT
printf 'EXTENT_RELEASE_BEGIN\\n'
/bin/extent-regress
printf 'EXTENT_RELEASE_END\\n'
/bin/extent-boundary
if /bin/extent-boundary-release; then
    printf 'EXTENT_REGRESS_FAILED: old implementation unexpectedly passed\\n'
    exit 1
fi
printf 'EXTENT_NEGATIVE_CONTROL_OK\\n'
/sbin/halt -p
''')
subprocess.run(['python3', str(root / 'tools/build-root-image.py'), '--source',
                str(stage), '--output', str(root / 'build/extent-test.img')],
               check=True, env=dict(os.environ,
               OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root / 'build/storage-devices.txt')))
