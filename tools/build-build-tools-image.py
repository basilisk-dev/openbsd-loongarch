#!/usr/bin/env python3
"""Stage release source generators for a native base-build prerequisite test."""
import os
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/build-tools-test-root'
source_stage = root/'build/toolchain-test-root'
if not (source_stage/'usr/bin/clang').exists():
    raise SystemExit('Build toolchain-image first')
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(source_stage, stage, symlinks=True)
for name in ('yacc', 'tsort', 'awk', 'm4', 'lex'):
    shutil.copytree(root/'upstream/openbsd-8.0/usr.bin'/name,
        stage/'usr/src/usr.bin'/name, ignore=shutil.ignore_patterns('CVS'))
for name in ('m4', 'lex'):
    shutil.copy2(root/'build/bootstrap-generators'/name/name, stage/'usr/bin'/name)
shutil.copy2(root/'bootstrap/user/build-tools-check.sh', stage/'etc/build-tools-check.sh')
size = sum(p.stat().st_size for p in stage.rglob('*') if p.is_file() and not p.is_symlink())
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/build-tools-test.img', '--size-mib', str((size*2 + (1<<20)-1)//(1<<20))],
    check=True, env=dict(os.environ,
        OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
