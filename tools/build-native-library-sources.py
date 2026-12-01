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
components = parser.add_mutually_exclusive_group()
components.add_argument('--with-csu', action='store_true', help='build native startup objects')
components.add_argument('--with-libc', action='store_true', help='build native libc with the current compiler and architecture headers')
components.add_argument('--with-pthread', action='store_true', help='build native pthread library')
args = parser.parse_args()
stage = root/'build/native-library-sources'
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()
directories = ('usr.bin/nm', 'usr.bin/mktemp', 'usr.bin/sort', 'usr.bin/join',
                  'usr.bin/lorder', 'lib/libl', 'lib/liby', 'lib/libz', 'lib/libutil', 'lib/libm')
if args.with_pthread:
    directories = ('lib/librthread', 'lib/libpthread', 'lib/libc')
elif args.with_libc:
    directories = ('usr.bin/ctags', 'lib/libc', 'lib/csu')
elif args.with_csu:
    directories = ('lib/csu', 'libexec/ld.so')
for directory in directories:
    shutil.copytree(root/'upstream/openbsd-8.0'/directory, stage/'src'/directory,
        ignore=shutil.ignore_patterns('CVS'))
if args.with_libc or args.with_csu or args.with_pthread:
    headers = stage/'include/machine'
    headers.mkdir(parents=True)
    for name in ('asm.h', 'profile.h'):
        shutil.copy2(root/'port/sys/arch/loongarch64/include'/name, headers/name)
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'clang'),
        str(root/'build/native-llvm/bin/clang')], check=True)
if args.with_pthread:
    shutil.copytree(root/'port/lib/libc', stage/'src/lib/libc', dirs_exist_ok=True)
    shutil.copy2(root/'bootstrap/user/native-pthread-check.sh', stage/'check.sh')
    for name in ('pthread-check.c', 'dynamic-lib.c'):
        shutil.copy2(root/'bootstrap/user'/name, stage/name)
elif args.with_libc:
    shutil.copy2(root/'build/base-programs/grep/grep', stage/'grep')
    shutil.copytree(root/'port/lib/libc', stage/'src/lib/libc', dirs_exist_ok=True)
    shutil.copy2(root/'bootstrap/user/native-libc-check.sh', stage/'check.sh')
    shutil.copy2(root/'bootstrap/user/native-libc-loaded.c', stage/'libc-loaded.c')
    shutil.copy2(root/'bootstrap/user/sdk-check.c', stage/'sdk-check.c')
elif args.with_csu:
    shutil.copytree(root/'port/lib/csu', stage/'src/lib/csu', dirs_exist_ok=True)
    shutil.copytree(root/'port/libexec/ld.so', stage/'src/libexec/ld.so', dirs_exist_ok=True)
    shutil.copy2(root/'bootstrap/user/native-csu-check.sh', stage/'check.sh')
    for name in ('sdk-check.c', 'static-pie-check.c'):
        shutil.copy2(root/'bootstrap/user'/name, stage/name)
else:
    shutil.copytree(root/'port/lib/libm', stage/'src/lib/libm', dirs_exist_ok=True)
    shutil.copy2(root/'bootstrap/user/math-check.c', stage/'math-check.c')
    shutil.copy2(root/'bootstrap/user/native-libraries-check.sh', stage/'check.sh')
    shutil.copy2(root/'bootstrap/user/native-shared-libraries-check.c', stage/'shared-check.c')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--size-mib', '256' if args.with_libc or args.with_csu or args.with_pthread else '32', '--output', str(args.output)], check=True)
