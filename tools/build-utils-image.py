#!/usr/bin/env python3
"""Stage release inspection and text utilities in a writable-root fixture."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/utils-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/storage-test-root', stage, symlinks=True)
for directory, names in [('bin', ['ls', 'date', 'hostname']),
    ('sbin', ['sysctl', 'ldconfig', 'ifconfig']), ('usr/sbin', ['mtree']), ('usr/bin', ['env', 'find', 'sed', 'head', 'tail',
    'wc', 'tee', 'cut', 'tr', 'uniq', 'basename', 'dirname', 'touch', 'readlink', 'openssl', 'nc'])]:
    (stage/directory).mkdir(parents=True, exist_ok=True)
    for name in names:
        subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/directory/name),
            str(root/'build/base-programs'/name/name)], check=True)
(stage/'usr/lib').mkdir(parents=True, exist_ok=True)
libraries = list((root/'build/libc-pic').glob('libc.so.*'))
if len(libraries) != 1:
    raise SystemExit('expected exactly one shared libc for the hints-cache check')
shutil.copy2(libraries[0], stage/'usr/lib'/libraries[0].name)
(stage/'etc/ssl').mkdir(parents=True, exist_ok=True)
for name in ('openssl.cnf', 'cert.pem', 'x509v3.cnf'):
    shutil.copy2(root/'upstream/openbsd-8.0/lib/libcrypto'/name, stage/'etc/ssl'/name)
shutil.copy2(root/'bootstrap/user/utils-check.sh', stage/'etc/utils-check.sh')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/utils-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
