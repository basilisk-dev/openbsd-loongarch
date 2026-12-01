#!/usr/bin/env python3
"""Stage disklabel/newfs with a blank disposable vnode-disk backing file."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/newfs-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/vnd-test-root', stage, symlinks=True)
with (stage/'nested.img').open('wb') as stream:
    stream.truncate(32 * 1024 * 1024)
for name in ('disklabel', 'newfs'):
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'sbin'/name),
        str(root/'build/base-programs'/name/name)], check=True)
(stage/'sbin/mount_mfs').symlink_to('newfs')
shutil.copy2(root/'bootstrap/user/newfs-check.sh', stage/'etc/newfs-check.sh')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/newfs-test.img', '--size-mib', '96'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/vnd-devices.txt')))
