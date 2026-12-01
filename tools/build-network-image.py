#!/usr/bin/env python3
"""Build and stage a native TCP test in the release-init image."""
import os
import shutil
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
out = root / 'build/network-check'
out.mkdir(exist_ok=True)
subprocess.run([os.environ.get('CLANG', 'clang'), '--target=loongarch64-unknown-openbsd',
    '-march=loongarch64', '-mabi=lp64d', '-mno-relax', '-fno-pic', '-fno-pie',
    '-fno-emulated-tls', '-ffreestanding', '-fno-stack-protector', '-O2', '-gdwarf-4', '-nostdinc',
    '-Ibuild/user-sysroot/usr/include', '-c', 'bootstrap/user/network-check.c',
    '-o', str(out/'main.o')], check=True)
subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch',
    '--no-relax', '-T', 'bootstrap/user/static.ld', 'build/csu/crt0.o',
    'build/csu/crtbegin.o', str(out/'main.o'), 'build/libc/libc.a', 'build/compiler-rt/libcompiler_rt.a',
    'build/csu/crtend.o', '-o', str(out/'network-check')], check=True)
print(out/'network-check')

stage = root/'build/network-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/init-test-root', stage, symlinks=True)
shutil.copy2(out/'network-check', stage/'bin/network-check')
for name in ('ifconfig', 'ping', 'route'):
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'sbin'/name),
        str(root/'build/base-programs'/name/name)], check=True)
(stage/'sbin/ping6').symlink_to('ping')
shutil.copy2(root/'bootstrap/user/network-check.sh', stage/'etc/network-check.sh')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/network-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/init-devices.txt')))
