#!/usr/bin/env python3
"""Stage release tcpdump and account data for live and saved packet tests."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/tcpdump-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/bpf-test-root', stage, symlinks=True)
for directory in ('usr/sbin', 'usr/bin', 'tmp', 'var/empty', 'var/run'):
    (stage/directory).mkdir(parents=True, exist_ok=True)
(stage/'tmp').chmod(0o1777)
for directory, names in (('usr/sbin', ('tcpdump', 'pwd_mkdb')),
                         ('usr/bin', ('grep', 'wc')), ('sbin', ('ping',))):
    for name in names:
        subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/directory/name),
            str(root/'build/base-programs'/name/name)], check=True)
for name in ('master.passwd', 'group'):
    shutil.copy2(root/'upstream/openbsd-8.0/etc'/name, stage/'etc'/name)
shutil.copy2(root/'bootstrap/user/tcpdump-check.sh', stage/'etc/tcpdump-check.sh')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/tcpdump-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/bpf-devices.txt')))
