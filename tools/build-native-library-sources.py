#!/usr/bin/env python3
"""Build read-only source media for extending the retained native build image."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/native-library-sources'
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()
for directory in ('usr.bin/nm', 'usr.bin/mktemp', 'usr.bin/sort', 'usr.bin/join',
                  'usr.bin/lorder', 'lib/libl', 'lib/liby'):
    shutil.copytree(root/'upstream/openbsd-8.0'/directory, stage/'src'/directory,
        ignore=shutil.ignore_patterns('CVS'))
shutil.copy2(root/'bootstrap/user/native-libraries-check.sh', stage/'check.sh')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/native-library-sources.img'], check=True)
