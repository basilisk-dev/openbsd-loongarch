#!/usr/bin/env python3
"""Build and stage a native kvm test in the release-init image."""
import os
import shutil
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
out = root / 'build/kvm-check'
out.mkdir(exist_ok=True)
subprocess.run([os.environ.get('CLANG', 'clang'), '--target=loongarch64-unknown-openbsd',
    '-march=loongarch64', '-mabi=lp64d', '-mno-relax', '-fno-pic', '-fno-pie',
    '-fno-emulated-tls', '-ffreestanding', '-fno-stack-protector', '-O2', '-gdwarf-4', '-nostdinc',
    '-Ibuild/user-sysroot/usr/include', '-c', 'bootstrap/user/kvm-check.c',
    '-o', str(out/'main.o')], check=True)
subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch',
    '--no-relax', '-T', 'bootstrap/user/static.ld', 'build/csu/crt0.o',
    'build/csu/crtbegin.o', str(out/'main.o'), 'build/libkvm/libkvm.a', 'build/libc/libc.a', 'build/compiler-rt/libcompiler_rt.a',
    'build/csu/crtend.o', '-o', str(out/'kvm-check')], check=True)
print(out/'kvm-check')

stage = root/'build/kvm-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/utils-test-root', stage, symlinks=True)
shutil.copy2(out/'kvm-check', stage/'bin/kvm-check')
for directory, name in [('sbin', 'dmesg'), ('bin', 'ps'), ('usr/bin', 'fstat'), ('usr/bin', 'vmstat')]:
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/directory/name),
        str(root/'build/base-programs'/name/name)], check=True)
shutil.copy2(root/'bootstrap/user/kvm-check.sh', stage/'etc/kvm-check.sh')
subprocess.run(['python3', 'tools/build-kvm-fixtures.py', str(stage/'etc')], check=True)
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/kvm-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
