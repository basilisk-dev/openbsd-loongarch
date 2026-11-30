#!/usr/bin/env python3
"""Compile through the bootstrap Clang driver and stage its runtime check."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
sdk = root/'build/cross-sdk'
cmd = [str(sdk/'bin/loongarch64-openbsd-clang'), '-O2', '-fstack-protector-all', '-fno-builtin-sqrt',
    'bootstrap/user/sdk-check.c', '-lm', '-o', str(sdk/'sdk-check')]
with (sdk/'driver.log').open('w') as log:
    subprocess.run(cmd + ['-###'], check=True, stdout=log, stderr=log)
subprocess.run(cmd, check=True)
# Verify the compiler emitted stack protection and native TLS in this test.
subprocess.run([str(sdk/'bin/loongarch64-openbsd-clang'), '-O2',
    '-fstack-protector-all', '-fno-builtin-sqrt', '-c', 'bootstrap/user/sdk-check.c', '-o', str(sdk/'sdk-check.o')], check=True)
symbols = subprocess.check_output(['llvm-nm', str(sdk/'sdk-check.o')], text=True)
assert '__stack_smash_handler' in symbols and '__guard_local' in symbols and '__emutls' not in symbols, symbols
relocs = subprocess.check_output(['llvm-readelf','-r',str(sdk/'sdk-check.o')],text=True)
assert 'TLS_LE' in relocs and 'sqrt' in symbols, (relocs, symbols)
segments = subprocess.check_output(['llvm-readelf', '-l', str(sdk/'sdk-check')], text=True)
# The custom script defines randomization as segment 7; no orphan sections may join it.
assert any(line.split() == ['07', '.openbsd.randomdata']
    for line in segments.splitlines()), segments
stage = root/'build/sdk-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/init-test-root', stage, symlinks=True)
shutil.copy2(sdk/'sdk-check', stage/'bin/sdk-check')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/sdk-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/init-devices.txt')))
