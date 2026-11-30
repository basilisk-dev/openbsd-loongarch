#!/usr/bin/env python3
"""Cross-compile release csu objects using the LoongArch startup definitions."""
import os
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
subprocess.run(['python3', 'tools/build-user-headers.py'], check=True)
source = root / 'upstream/openbsd-8.0/lib/csu'
out = root / 'build/csu'
out.mkdir(exist_ok=True)
flags = [os.environ.get('CLANG', 'clang'), '--target=loongarch64-unknown-openbsd',
         '-march=loongarch64', '-mabi=lp64d', '-mno-relax', '-ffreestanding',
         '-fno-stack-protector', '-O2', '-gdwarf-4', '-nostdinc',
         '-Ibuild/user-sysroot/usr/include', '-Iport/lib/csu/loongarch64']
for name in ['crt0', 'Scrt0', 'crtbegin', 'crtend', 'crtbeginS', 'crtendS', 'crtbeginP', 'crtendP']:
    model = ['-fPIE'] if (name == 'Scrt0' or name.endswith('P')) else ['-fPIC'] if name.endswith('S') else ['-fno-pic', '-fno-pie']
    subprocess.run(flags + model + ['-c', str(source / (('crt0' if name == 'Scrt0' else name[:-1] if name.endswith('P') else name) + '.c')),
                                   '-o', str(out / (name + '.o'))], check=True)
    print(out / (name + '.o'))
subprocess.run(flags + ['-fPIE', '-fno-builtin', '-DRCRT0', '-DBOOT_H="boot.h"',
    '-Iport/libexec/ld.so/loongarch64', '-I'+str(root/'upstream/openbsd-8.0/libexec/ld.so'),
    '-c', str(source/'crt0.c'), '-o', str(out/'rcrt0.o')], check=True)
print(out/'rcrt0.o')
# These are real startup objects; libc dependencies intentionally remain
# undefined until a complete library is linked. Do not provide test stubs.
subprocess.run(['llvm-nm', '--undefined-only', *map(str, sorted(out.glob('*.o')))],
               check=True, stdout=(out / 'unresolved.txt').open('w'))
