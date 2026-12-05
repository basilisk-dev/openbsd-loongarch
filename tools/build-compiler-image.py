#!/usr/bin/env python3
"""Stage a native compiler self-build independently of the Perl/world bootstrap."""
import os
from pathlib import Path
import shutil
import subprocess
from world_support import install
root = Path(__file__).resolve().parent.parent
stage = root/'build/compiler-build-test-root'
if stage.exists(): shutil.rmtree(stage)
shutil.copytree(root/'build/world-build-test-root', stage, symlinks=True)
shutil.copytree(root/'port', stage/'usr/src', dirs_exist_ok=True, symlinks=True)
shutil.copy2(root/'port/gnu/llvm/clang/lib/Driver/ToolChains/Clang.cpp',
    stage/'usr/src/gnu/llvm/clang/lib/Driver/ToolChains/Clang.cpp')
install(stage)
shutil.copy2(root/'bootstrap/user/compiler-build.sh', stage/'etc/compiler-build.sh')
shutil.copy2(root/'bootstrap/user/rounding-builtin-check.c', stage/'etc/rounding-builtin-check.c')
for fixture in ('compiler-runtime-build.sh', 'compiler-runtime-install.sh', 'compiler-runtime-check.sh', 'mesa-tls-check.sh',
                'cxx-dlopen-check.sh', 'cache-sync-check.c'):
    shutil.copy2(root/'bootstrap/user'/fixture, stage/'etc'/fixture)
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(root/'build/compiler-build-test.img'), '--size-mib', '65536'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
