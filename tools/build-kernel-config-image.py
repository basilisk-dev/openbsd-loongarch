#!/usr/bin/env python3
"""Stage release config(8) and the kernel sources for native configuration."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--native', action='store_true', help='compile and link the kernel inside the guest')
args = parser.parse_args()
name = 'kernel-native' if args.native else 'kernel-config'
stage = root/f'build/{name}-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/bootstrap-tools-test-root', stage, symlinks=True)
shutil.copytree(root/'upstream/openbsd-8.0/sys', stage/'usr/src/sys',
    ignore=shutil.ignore_patterns('CVS'))
shutil.copytree(root/'port/sys', stage/'usr/src/sys', dirs_exist_ok=True)
subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'usr/sbin/config'),
    str(root/'build/base-programs/config/config')], check=True)
if args.native:
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'usr/bin/llvm-size'),
        str(root/'build/native-llvm/bin/llvm-size')], check=True)
    (stage/'usr/bin/size').unlink(missing_ok=True)
    (stage/'usr/bin/size').symlink_to('llvm-size')
    for tool in ('yacc', 'tsort', 'awk', 'nm', 'mktemp'):
        shutil.copytree(root/'upstream/openbsd-8.0/usr.bin'/tool,
            stage/'usr/src/usr.bin'/tool, ignore=shutil.ignore_patterns('CVS'),
            dirs_exist_ok=True)
    shutil.copy2(root/'build/base-programs/logname/logname', stage/'usr/bin/logname')
    (stage/'etc/kernel-mk.conf').write_text('BUILDUSER=root\nWOBJGROUP=wheel\n')
shutil.copy2(root/f'bootstrap/user/{name}-check.sh', stage/f'etc/{name}-check.sh')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', f'build/{name}-test.img', '--size-mib', '4096' if args.native else '2048'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
