#!/usr/bin/env python3
"""Stage static/shared release libcrypto clients for QEMU."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
out = root/'build/crypto-check'
out.mkdir(exist_ok=True)
cc = str(root/'build/cross-sdk/bin/loongarch64-openbsd-clang')
common = ['-O2', '-Wall', '-Wextra', '-Werror', '-Ibuild/libcrypto/include']
subprocess.run([cc, *common, '-DSTATIC_CHECK', 'bootstrap/user/crypto-check.c',
    'build/libcrypto/libcrypto.a', '-o', str(out/'crypto-static')], check=True)
subprocess.run([cc, *common, '-fPIE', '-c', 'bootstrap/user/crypto-check.c',
    '-o', str(out/'main.o')], check=True)
libraries = []
for directory, pattern in (('libcrypto', 'libcrypto.so.*'), ('libc-pic', 'libc.so.*')):
    matches = list((root/'build'/directory).glob(pattern))
    if len(matches) != 1:
        raise SystemExit(f'expected exactly one {directory}/{pattern}')
    libraries += matches
subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch',
    '--no-relax', '-pie', '--defsym=PIE_BASE=0', '-T', 'bootstrap/user/dynamic.ld',
    '--dynamic-linker', '/usr/libexec/ld.so', '-rpath', '/usr/lib',
    'build/csu/Scrt0.o', 'build/csu/crtbeginP.o', str(out/'main.o'),
    *map(str, libraries), 'build/compiler-rt/libcompiler_rt.a',
    'build/csu/crtendP.o', '-o', str(out/'crypto-shared')], check=True)
subprocess.run(['python3', 'tools/check-elf-layout.py', str(out/'crypto-shared')], check=True)
stage = root/'build/crypto-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/init-test-root', stage, symlinks=True)
(stage/'usr/lib').mkdir(parents=True, exist_ok=True)
(stage/'usr/libexec').mkdir(parents=True, exist_ok=True)
shutil.copy2(root/'build/ldso/ld.so', stage/'usr/libexec/ld.so')
for library in libraries:
    shutil.copy2(library, stage/'usr/lib'/library.name)
for name in ('crypto-static', 'crypto-shared'):
    shutil.copy2(out/name, stage/'bin'/name)
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/crypto-test.img', '--size-mib', '64'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/init-devices.txt')))
