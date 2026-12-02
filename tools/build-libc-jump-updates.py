#!/usr/bin/env python3
"""Rebuild native libc and validate jump/FPU state in its real shared library."""
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
stage = root/'build/libc-jump-updates'
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()
shutil.copytree(root/'port/lib/libc/arch/loongarch64', stage/'arch')
shutil.copytree(root/'upstream/openbsd-8.0/regress/lib/libc/setjmp-fpu', stage/'tests')
for name in ('sdk-check.c', 'native-libc-loaded.c', 'clang-resource-install.sh'):
    shutil.copy2(root/'bootstrap/user'/name, stage/name)
shutil.copy2(root/'bootstrap/user/libc-jump-check.sh', stage/'check.sh')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source',
                str(stage), '--output', str(root/'build/libc-jump-updates.img'),
                '--size-mib', '16'], check=True)
