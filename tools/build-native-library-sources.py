#!/usr/bin/env python3
"""Build read-only source media for extending the retained native build image."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, default=Path('build/native-library-sources.img'))
args = parser.parse_args()
stage = root/'build/native-library-sources'
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()
for directory in ('usr.bin/nm', 'usr.bin/mktemp', 'usr.bin/sort', 'usr.bin/join',
                  'usr.bin/lorder', 'lib/libl', 'lib/liby', 'lib/libz', 'lib/libutil'):
    shutil.copytree(root/'upstream/openbsd-8.0'/directory, stage/'src'/directory,
        ignore=shutil.ignore_patterns('CVS'))
shutil.copy2(root/'bootstrap/user/native-libraries-check.sh', stage/'check.sh')
shutil.copy2(root/'bootstrap/user/native-shared-libraries-check.c', stage/'shared-check.c')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', str(args.output)], check=True)
