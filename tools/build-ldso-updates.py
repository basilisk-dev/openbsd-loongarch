#!/usr/bin/env python3
"""Stage native loader rebuild and pristine regressions on a retained world disk."""
import argparse
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, default=root/'build/ldso-updates.img')
args = parser.parse_args()
stage = root/'build/ldso-updates'
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()
shutil.copytree(root/'port/libexec/ld.so', stage/'loader')
shutil.copytree(root/'upstream/openbsd-8.0/regress/libexec/ld.so',
                stage/'regress', symlinks=True)
shutil.copy2(root/'bootstrap/user/ldso-build.sh', stage/'check.sh')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source',
                str(stage), '--output', str(args.output), '--size-mib', '32'], check=True)
