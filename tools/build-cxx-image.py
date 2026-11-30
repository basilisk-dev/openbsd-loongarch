#!/usr/bin/env python3
"""Build and stage the native C++ runtime fixture."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
sdk = root/'build/cross-sdk'
release = root/'upstream/openbsd-8.0'
cmd = [str(sdk/'bin/loongarch64-openbsd-clang'), '-std=c++23', '-O2',
    '-nostdinc++', '-nostdlib++', '-I'+str(release/'gnu/llvm/libcxx/include'),
    '-I'+str(release/'gnu/lib/libcxx/include/c++/v1'),
    'bootstrap/user/cxx-check.cpp', '-Wl,--start-group',
    'build/libcxx/libc++.a', 'build/libcxxabi/libc++abi.a',
    'build/pthread-static/libpthread.a', '-Wl,--end-group', '-lm',
    '-o', str(sdk/'cxx-check')]
subprocess.run(cmd, check=True)
stage = root/'build/cxx-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/init-test-root', stage, symlinks=True)
shutil.copy2(sdk/'cxx-check', stage/'bin/cxx-check')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/cxx-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/init-devices.txt')))
