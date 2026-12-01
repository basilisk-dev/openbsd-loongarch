#!/usr/bin/env python3
"""Stage a dynamically linked C++ runtime integration test."""
import os
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
os.chdir(root)
out = root/'build/cxx-shared-check'
out.mkdir(exist_ok=True)
subprocess.run([str(root/'build/cross-sdk/bin/loongarch64-openbsd-clang++'),
    '-std=c++23', '-O2', '-fPIE', '-DSHARED_CXX_CHECK', '-c',
    'bootstrap/user/cxx-check.cpp', '-o', str(out/'main.o')], check=True)
libraries = []
for directory, pattern in (('libcxx-pic', 'libc++.so.*'),
        ('libcxxabi-pic', 'libc++abi.so.*'), ('pthread', 'libpthread.so.*'),
        ('libm-pic', 'libm.so.*'), ('libc-pic', 'libc.so.*')):
    matches = list((root/'build'/directory).glob(pattern))
    if len(matches) != 1:
        raise SystemExit(f'expected one {directory}/{pattern}, found {matches}')
    libraries += matches
subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch',
    '--no-relax', '-pie', '--eh-frame-hdr', '--defsym=PIE_BASE=0',
    '-T', 'bootstrap/user/dynamic.ld', '--dynamic-linker', '/usr/libexec/ld.so',
    '-rpath', '/usr/lib', 'build/csu/Scrt0.o', 'build/csu/crtbeginP.o',
    str(out/'main.o'), *map(str, libraries), 'build/compiler-rt/libcompiler_rt.a',
    'build/csu/crtendP.o', '-o', str(out/'cxx-check')], check=True)
subprocess.run(['python3', 'tools/check-elf-layout.py', str(out/'cxx-check')], check=True)
stage = root/'build/cxx-shared-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/init-test-root', stage, symlinks=True)
(stage/'usr/libexec').mkdir(parents=True, exist_ok=True)
(stage/'usr/lib').mkdir(parents=True, exist_ok=True)
shutil.copy2(root/'build/ldso/ld.so', stage/'usr/libexec/ld.so')
for library in libraries:
    shutil.copy2(library, stage/'usr/lib'/library.name)
shutil.copy2(out/'cxx-check', stage/'bin/cxx-check')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/cxx-shared-test.img', '--size-mib', '64'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/init-devices.txt')))
