#!/usr/bin/env python3
"""Stage native LLVM TableGen and a real compiler table-generation workload."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/tablegen-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/utils-test-root', stage, symlinks=True)
(stage/'tmp').mkdir(exist_ok=True)
(stage/'tmp').chmod(0o1777)
subprocess.run(['llvm-strip','--strip-debug','-o',str(stage/'usr/bin/llvm-min-tblgen'),
    str(root/'build/native-llvm/bin/llvm-min-tblgen')],check=True)
shutil.copy2(root/'upstream/openbsd-8.0/gnu/llvm/llvm/include/llvm/CodeGen/ValueTypes.td',stage/'etc/ValueTypes.td')
shutil.copy2(root/'bootstrap/user/tablegen-check.sh',stage/'etc/tablegen-check.sh')
subprocess.run(['python3','tools/build-root-image.py','--source',str(stage),
    '--output','build/tablegen-test.img'],check=True,
    env=dict(os.environ,OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
