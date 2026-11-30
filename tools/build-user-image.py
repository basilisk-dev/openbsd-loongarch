#!/usr/bin/env python3
"""Stage the native ABI fixture separately from the empty-userland root test."""
import argparse
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--init', type=Path, default=root / 'build/user-init')
parser.add_argument('--output', type=Path, default=root / 'build/user-test.img')
args = parser.parse_args()
stage = root / 'build' / (args.output.stem + '-root')
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root / 'tools/fixtures/root', stage)
(stage / 'sbin').mkdir()
shutil.copy2(args.init, stage / 'sbin/init')
subprocess.run(['python3', str(root / 'tools/build-root-image.py'),
                '--source', str(stage), '--output', str(args.output)],
               check=True)
