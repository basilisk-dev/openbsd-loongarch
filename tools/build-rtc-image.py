#!/usr/bin/env python3
"""Build and stage a native rtc test in the release-init image."""
import os
import shutil
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
out = root / 'build/rtc-check'
out.mkdir(exist_ok=True)
subprocess.run([os.environ.get('CLANG', 'clang'), '--target=loongarch64-unknown-openbsd',
    '-march=loongarch64', '-mabi=lp64d', '-mno-relax', '-fno-pic', '-fno-pie',
    '-fno-emulated-tls', '-ffreestanding', '-fno-stack-protector', '-O2', '-gdwarf-4', '-nostdinc',
    '-Ibuild/user-sysroot/usr/include', '-c', 'bootstrap/user/rtc-check.c',
    '-o', str(out/'main.o')], check=True)
subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch',
    '--no-relax', '-T', 'bootstrap/user/static.ld', 'build/csu/crt0.o',
    'build/csu/crtbegin.o', str(out/'main.o'), 'build/libc/libc.a', 'build/compiler-rt/libcompiler_rt.a',
    'build/csu/crtend.o', '-o', str(out/'rtc-check')], check=True)
print(out/'rtc-check')

stage = root/'build/rtc-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/init-test-root', stage, symlinks=True)
shutil.copy2(out/'rtc-check', stage/'bin/rtc-check')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/rtc-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/init-devices.txt')))
