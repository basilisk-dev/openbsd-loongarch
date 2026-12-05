#!/usr/bin/env python3
"""Stage the complete release source tree for native base-system build attempts."""
import os
import argparse
from pathlib import Path
import shutil
import subprocess
from world_support import install, install_perl
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--perl-archive', type=Path, help='validated native Perl runtime archive')
args = parser.parse_args()
os.chdir(root)
stage = root/'build/world-build-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/toolchain-test-root', stage, symlinks=True)
source = stage/'usr/src'
shutil.rmtree(source)
shutil.copytree(root/'upstream/openbsd-8.0', source, symlinks=True,
    ignore=shutil.ignore_patterns('CVS'))
shutil.copytree(root/'port', source, symlinks=True, dirs_exist_ok=True)
# Use the tracked driver overlay, independently of host build artifacts.
shutil.copy2(root/'port/gnu/llvm/clang/lib/Driver/ToolChains/Clang.cpp',
    source/'gnu/llvm/clang/lib/Driver/ToolChains/Clang.cpp')
install(stage)
if args.perl_archive:
    install_perl(stage, args.perl_archive)
for directory in ('usr/obj', 'var/tmp', 'var/db', 'tmp'):
    (stage/directory).mkdir(parents=True, exist_ok=True)
(stage/'tmp').chmod(0o1777)
(stage/'var/tmp').chmod(0o1777)
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/world-build-test.img', '--size-mib', '16384'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
print('Full source tree staged with port overlays; native make build is not yet validated.')
