#!/usr/bin/env python3
"""Cross-compile MI DDB consumers with the LoongArch machine interface.

Requires a configured SERVICES kernel tree. This is an interface compilation
check, not a kernel link or a runtime debugger qualification.
"""
import os
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent.parent
output = root / 'build/ddb-interface-check'
output.mkdir(exist_ok=True)
machine = root / 'port/sys/arch/loongarch64'
files = [root / 'build/sys/ddb' / name for name in (
    'db_access.c', 'db_break.c', 'db_run.c', 'db_trap.c',
    'db_variables.c', 'db_examine.c')]
files += [machine / 'loongarch64' / name for name in (
    'db_instruction.c', 'db_disasm.c', 'db_translate.c', 'db_memory.c',
    'db_mp.c', 'db_interface.c', 'db_entry.S', 'db_trace.c', 'trap.c', 'cpu.c',
    'machdep.c', 'startup.c', 'dump.c')]
flags = [os.environ.get('CLANG', 'clang'),
         '--target=loongarch64-unknown-openbsd', '-ffreestanding', '-nostdinc',
         '-I' + str(root / 'build/kernel/SERVICES'),
         '-I' + str(root / 'build/sys'), '-I' + str(root / 'build/sys/arch'),
         '-D_KERNEL', '-DDDB', '-DDIAGNOSTIC', '-Wall', '-Werror', '-Wno-unused-but-set-variable',
         '-Wno-pointer-sign']
for mode, extra in (('up', []), ('mp', ['-DMULTIPROCESSOR'])):
    for source in files:
        target = output / (mode + '-' + source.with_suffix('.o').name)
        subprocess.run(flags + extra + ['-c', str(source), '-o', str(target)],
                       check=True)
        print(f'PASS: {mode}: {source.name}')
