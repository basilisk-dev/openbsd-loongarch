#!/usr/bin/env python3
"""Build and stage the native C++ runtime fixture."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
sdk = root/'build/cross-sdk'
cmd = [str(sdk/'bin/loongarch64-openbsd-clang++'), '-std=c++23', '-O2',
    'bootstrap/user/cxx-check.cpp', '-o', str(sdk/'cxx-check')]
with (sdk/'cxx-driver.log').open('w') as log:
    subprocess.run(cmd + ['-###'], check=True, stdout=log, stderr=log)
subprocess.run(cmd, check=True)
# Also exercise the compile-only and object-only link paths used by make.
subprocess.run([str(sdk/'bin/loongarch64-openbsd-clang++'), '-std=c++23', '-O2',
    '-c', 'bootstrap/user/cxx-check.cpp', '-o', str(sdk/'cxx-check.o')], check=True)
subprocess.run([str(sdk/'bin/loongarch64-openbsd-clang++'), str(sdk/'cxx-check.o'),
    '-o', str(sdk/'cxx-check')], check=True)
stage = root/'build/cxx-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/init-test-root', stage, symlinks=True)
shutil.copy2(sdk/'cxx-check', stage/'bin/cxx-check')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/cxx-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/init-devices.txt')))
