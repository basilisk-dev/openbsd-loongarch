#!/usr/bin/env python3
"""Build the user-mode vector context fixture for QEMU's la464 CPU."""
import os
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/vector-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/init-test-root', stage, symlinks=True)
subprocess.run([str(root/'build/cross-sdk/bin/loongarch64-openbsd-clang'),
    '-O2', '-mlasx', '-fno-vectorize', '-fno-slp-vectorize',
    'bootstrap/user/vector-check.c', '-o', str(stage/'bin/vector-check')], check=True)
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/vector-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/init-devices.txt')))
