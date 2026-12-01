#!/usr/bin/env python3
"""Stage the complete release source tree for native base-system build attempts."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/world-build-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/toolchain-test-root', stage, symlinks=True)
source = stage/'usr/src'
shutil.rmtree(source)
shutil.copytree(root/'upstream/openbsd-8.0', source, symlinks=True,
    ignore=shutil.ignore_patterns('CVS'))
shutil.copytree(root/'port', source, symlinks=True, dirs_exist_ok=True)
# Reuse the guarded source adaptation that produced the validated native driver.
shutil.copy2(root/'build/native-llvm/libclangDriver/Clang.cpp',
    source/'gnu/llvm/clang/lib/Driver/ToolChains/Clang.cpp')
for directory, names in (('usr/bin', ('id', 'su', 'openssl', 'nc', 'grep', 'ctags', 'rpcgen', 'arch', 'getent', 'jot', 'comm', 'split')),
        ('bin', ('expr', 'rmdir', 'df')), ('usr/sbin', ('mtree', 'dev_mkdb', 'config')), ('sbin', ('ldconfig', 'ifconfig', 'route'))):
    (stage/directory).mkdir(parents=True, exist_ok=True)
    for name in names:
        subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/directory/name),
            str(root/'build/base-programs'/name/name)], check=True)
for name, target in (('cpp', 'clang'), ('egrep', 'grep'), ('fgrep', 'grep')):
    link = stage/'usr/bin'/name
    link.unlink(missing_ok=True)
    link.symlink_to(target)
for name, target in (('sbin/chown', '../bin/chmod'), ('bin/chgrp', 'chmod')):
    link = stage/name
    link.unlink(missing_ok=True)
    link.symlink_to(target)
for name in ('m4', 'lex'):
    shutil.copy2(root/'build/bootstrap-generators'/name/name, stage/'usr/bin'/name)
(stage/'etc/ssl').mkdir(parents=True, exist_ok=True)
for name in ('openssl.cnf', 'cert.pem', 'x509v3.cnf'):
    shutil.copy2(root/'upstream/openbsd-8.0/lib/libcrypto'/name, stage/'etc/ssl'/name)
for directory in ('usr/obj', 'var/tmp', 'var/db', 'tmp'):
    (stage/directory).mkdir(parents=True, exist_ok=True)
(stage/'tmp').chmod(0o1777)
(stage/'var/tmp').chmod(0o1777)
# Bootstrap as root inside this disposable guest; retain all build components.
(stage/'etc/world-mk.conf').write_text('BUILDUSER=root\nWOBJGROUP=wheel\n')
shutil.copy2(root/'bootstrap/user/world-build.sh', stage/'etc/world-build.sh')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/world-build-test.img', '--size-mib', '16384'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
print('Full source tree staged with port overlays; native make build is not yet validated.')
