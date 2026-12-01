#!/usr/bin/env python3
"""Stage current port/build prerequisites onto a retained world-build root."""
from pathlib import Path
import shutil
import subprocess
from world_support import install
root = Path(__file__).resolve().parent.parent
stage = root/'build/world-updates'
if stage.exists():
    shutil.rmtree(stage)
payload = stage/'root'
payload.mkdir(parents=True)
# Retain the native m4/lex already built by the generator-bootstrap run.
install(payload, seed_generators=False)
shutil.copytree(root/'port', payload/'usr/src', dirs_exist_ok=True)
driver = payload/'usr/src/gnu/llvm/clang/lib/Driver/ToolChains/Clang.cpp'
driver.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(root/'build/native-llvm/libclangDriver/Clang.cpp', driver)
(stage/'check.sh').write_text('''#!/bin/sh
set -eu
cp -Rp /mnt/root/. /
exec /bin/sh /etc/world-build.sh
''')
size = sum(p.stat().st_size for p in stage.rglob('*') if p.is_file() and not p.is_symlink())
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(root/'build/world-updates.img'), '--size-mib', str(max(64, (size*2+(1<<20)-1)//(1<<20)))], check=True)
