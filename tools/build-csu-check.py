#!/usr/bin/env python3
"""Link a native program with release csu and the full static libc archive."""
import os
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
out = root / 'build/csu-check'
out.mkdir(exist_ok=True)
subprocess.run([os.environ.get('CLANG', 'clang'), '--target=loongarch64-unknown-openbsd',
    '-march=loongarch64', '-mabi=lp64d', '-mno-relax', '-fno-pic', '-fno-pie',
    '-fno-emulated-tls', '-ffreestanding', '-fno-stack-protector', '-O2', '-gdwarf-4', '-nostdinc',
    '-Ibuild/user-sysroot/usr/include', '-c', 'bootstrap/user/csu-check.c',
    '-o', str(out/'main.o')], check=True)
subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch',
    '--no-relax', '-T', 'bootstrap/user/static.ld', 'build/csu/crt0.o',
    'build/csu/crtbegin.o', str(out/'main.o'), 'build/libc/libc.a', 'build/compiler-rt/libcompiler_rt.a',
    'build/csu/crtend.o', '-o', str(out/'init')], check=True)
print(out/'init')
