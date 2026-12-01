#!/usr/bin/env python3
"""Stage release config(8) and the kernel sources for native configuration."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/kernel-config-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/bootstrap-tools-test-root', stage, symlinks=True)
shutil.copytree(root/'upstream/openbsd-8.0/sys', stage/'usr/src/sys',
    ignore=shutil.ignore_patterns('CVS'))
shutil.copytree(root/'port/sys', stage/'usr/src/sys', dirs_exist_ok=True)
subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'usr/sbin/config'),
    str(root/'build/base-programs/config/config')], check=True)
shutil.copy2(root/'bootstrap/user/kernel-config-check.sh', stage/'etc/kernel-config-check.sh')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/kernel-config-test.img', '--size-mib', '2048'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
