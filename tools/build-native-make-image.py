#!/usr/bin/env python3
"""Stage native release make and system makefiles for guest build tests."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/native-make-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/utils-test-root', stage, symlinks=True)
(stage/'tmp').mkdir(exist_ok=True)
(stage/'tmp').chmod(0o1777)
subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'usr/bin/make'),
    str(root/'build/base-programs/make/make')], check=True)
for source, name in [('xinstall', 'install'), ('stat', 'stat')]:
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'usr/bin'/name),
        str(root/'build/base-programs'/source/source)], check=True)
shutil.copytree(root/'upstream/openbsd-8.0/share/mk', stage/'usr/share/mk')
shutil.copy2(root/'bootstrap/user/native-make-check.sh', stage/'etc/native-make-check.sh')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/native-make-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
