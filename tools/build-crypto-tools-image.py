#!/usr/bin/env python3
"""Stage release openssl and netcat integration checks."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/crypto-tools-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/utils-test-root', stage, symlinks=True)
for name in ('openssl', 'nc'):
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'usr/bin'/name),
        str(root/'build/base-programs'/name/name)], check=True)
(stage/'etc/ssl').mkdir(parents=True, exist_ok=True)
shutil.copy2(root/'upstream/openbsd-8.0/lib/libcrypto/openssl.cnf', stage/'etc/ssl/openssl.cnf')
shutil.copy2(root/'bootstrap/user/crypto-tools-check.sh', stage/'etc/crypto-tools-check.sh')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/crypto-tools-test.img', '--size-mib', '64'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
