#!/usr/bin/env python3
"""Stage native source-build support tools and RPC generation checks."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/bootstrap-tools-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/toolchain-test-root', stage, symlinks=True)
for name in ('grep', 'ctags', 'rpcgen', 'arch', 'expr', 'rmdir', 'getent', 'jot', 'df', 'comm', 'split', 'mandoc'):
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/('bin' if name in ('expr', 'rmdir', 'df') else 'usr/bin')/name),
        str(root/'build/base-programs'/name/name)], check=True)
for directory, name in (('usr/sbin', 'dev_mkdb'), ('usr/bin', 'su'), ('usr/bin', 'id')):
    (stage/directory).mkdir(parents=True, exist_ok=True)
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/directory/name),
        str(root/'build/base-programs'/name/name)], check=True)
for name, target in (('cpp', 'clang'), ('egrep', 'grep'), ('fgrep', 'grep'), ('man', 'mandoc'), ('apropos', 'mandoc'), ('whatis', 'mandoc')):
    link = stage/'usr/bin'/name
    link.unlink(missing_ok=True)
    link.symlink_to(target)
(stage/'usr/sbin/makewhatis').symlink_to('../bin/mandoc')
for name, target in (('sbin/chown', '../bin/chmod'), ('bin/chgrp', 'chmod')):
    link = stage/name
    link.unlink(missing_ok=True)
    link.symlink_to(target)
shutil.copy2(root/'bootstrap/user/bootstrap-tools-check.sh', stage/'etc/bootstrap-tools-check.sh')
size = sum(p.stat().st_size for p in stage.rglob('*') if p.is_file() and not p.is_symlink())
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/bootstrap-tools-test.img', '--size-mib', str((size*2+(1<<20)-1)//(1<<20))],
    check=True, env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
