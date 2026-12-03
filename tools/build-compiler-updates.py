#!/usr/bin/env python3
"""Resume a retained compiler-build disk with current compiler adaptations."""
import argparse
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--self-rebuild', action='store_true',
    help='install the completed native compiler, clean objects, and rebuild with it')
parser.add_argument('--output', type=Path, default=root/'build/compiler-updates.img',
    help='choose a distinct output while earlier update media is mounted')
args = parser.parse_args()
stage = root/'build/compiler-updates'
if stage.exists():
    shutil.rmtree(stage)
payload = stage/'root'
(payload/'etc').mkdir(parents=True)
shutil.copy2(root/'bootstrap/user/compiler-build.sh', payload/'etc/compiler-build.sh')
shutil.copy2(root/'bootstrap/user/clang-resource-install.sh', payload/'etc/clang-resource-install.sh')
shutil.copy2(root/'bootstrap/user/rounding-builtin-check.c', payload/'etc/rounding-builtin-check.c')
for fixture in ('compiler-runtime-check.sh', 'mesa-tls-check.sh',
                'cxx-dlopen-check.sh', 'cache-sync-check.c'):
    shutil.copy2(root/'bootstrap/user'/fixture, payload/'etc'/fixture)
shutil.copytree(root/'port/gnu', payload/'usr/src/gnu', symlinks=True)
driver = payload/'usr/src/gnu/llvm/clang/lib/Driver/ToolChains/Clang.cpp'
driver.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(root/'build/native-llvm/libclangDriver/Clang.cpp', driver)
(stage/'check.sh').write_text('''#!/bin/sh
set -eu
cp -Rp /mnt/root/. /
''' + ('export COMPILER_SELF_REBUILD=1\n' if args.self_rebuild else '') +
    'exec /bin/sh /etc/compiler-build.sh\n')
size = sum(p.stat().st_size for p in stage.rglob('*') if p.is_file() and not p.is_symlink())
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(args.output), '--size-mib', str(max(16, (size*2+(1<<20)-1)//(1<<20)))], check=True)
