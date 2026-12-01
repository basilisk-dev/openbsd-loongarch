#!/usr/bin/env python3
"""Build the System V IPC and FIFO test image."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/ipc-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/storage-test-root', stage, symlinks=True)
(stage/'tmp').mkdir(exist_ok=True)
subprocess.run([str(root/'build/cross-sdk/bin/loongarch64-openbsd-clang'),
    '-O2', '-Wall', '-Wextra', '-Werror', 'bootstrap/user/ipc-check.c',
    '-o', str(stage/'bin/ipc-check')], check=True)
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/ipc-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
