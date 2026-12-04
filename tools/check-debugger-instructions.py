#!/usr/bin/env python3
"""Check the real DDB branch decoder against LLVM-assembled instructions.

This tests decoding only, not breakpoint insertion, SMP stopping or DDB entry.
"""
import os
from pathlib import Path
import random
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
machine = root / 'port/sys/arch/loongarch64'
rng = random.Random(6480)
cases = []
mask = (1 << 64) - 1
regs = [(0xffff800000010000 + i * 0x1000) for i in range(32)]
# Deliberately give slot zero a nonzero value; architectural r0 stays zero.


def add(asm, flags, offset=4, base=None):
    pc = rng.choice([0, 4, 0xffff800000100000, mask - 3])
    cases.append((asm, pc, flags, ((pc if base is None else base) + offset) & mask))


for name, operands, bits, flags in [
    ('beq', '$a0, $a1, ', 16, 1), ('bne', '$s0, $s1, ', 16, 1),
    ('blt', '$t0, $t1, ', 16, 1), ('bge', '$a7, $zero, ', 16, 1),
    ('bltu', '$ra, $sp, ', 16, 1), ('bgeu', '$s8, $s7, ', 16, 1),
    ('beqz', '$s0, ', 21, 1), ('bnez', '$a0, ', 21, 1),
    ('bceqz', '$fcc0, ', 21, 1), ('bcnez', '$fcc7, ', 21, 1),
    ('b', '', 26, 1), ('bl', '', 26, 3),
]:
    lo, hi = -(1 << (bits - 1)), (1 << (bits - 1)) - 1
    offsets = [lo, lo + 1, -65537, -65536, -1, 0, 1, 65535, 65536, hi - 1, hi]
    offsets += [rng.randint(lo, hi) for _ in range(32)]
    for words in offsets:
        if lo <= words <= hi:
            add(f'{name} {operands}{words * 4}', flags, words * 4)

for rj in range(32):
    for rd in (0, 1, 4, 31):
        for offset in (-131072, -4, 0, 4, 131068):
            flags = 1 | (2 if rd == 1 else 0)
            if rj == 1 and rd == 0 and offset == 0:
                flags |= 4
            add(f'jirl $r{rd}, $r{rj}, {offset}', flags, offset,
                0 if rj == 0 else regs[rj])

for asm in ('addi.d $a0, $a1, 1', 'break 0', 'ertn', 'nop',
            '.word 0x48000200', '.word 0xffffffff'):
    add(asm, 0)

assembly = '\n'.join(c[0] for c in cases) + '\n'
# .word directives do not have show-encoding comments. Assemble an ELF object,
# then extract its .text bytes, including the deliberately invalid encodings.
with tempfile.TemporaryDirectory(prefix='loong-ddb-decode-') as directory:
    tmp = Path(directory)
    obj = tmp / 'instructions.o'
    subprocess.run([os.environ.get('LLVM_MC', 'llvm-mc'),
                    '--triple=loongarch64', '--filetype=obj', '-o', str(obj)],
                   input=assembly, text=True, check=True)
    subprocess.run([os.environ.get('LLVM_OBJCOPY', 'llvm-objcopy'),
                    '--dump-section', f'.text={tmp / "instructions.bin"}', str(obj)],
                   check=True)
    data = (tmp / 'instructions.bin').read_bytes()
    assert len(data) == 4 * len(cases), (len(data), len(cases))
    (tmp / 'machine').symlink_to(machine / 'include', target_is_directory=True)
    harness = tmp / 'check.c'
    harness.write_text('''#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
#include <machine/db_instruction.h>
int main(void) {
    uint32_t insn;
    uint64_t pc;
    register_t regs[32];
    for (unsigned i = 0; i < 32; i++)
        regs[i] = UINT64_C(0xffff800000010000) + i * 0x1000;
    while (scanf("%" SCNx32 " %" SCNx64, &insn, &pc) == 2)
        printf("%d %" PRIx64 "\\n", db_la_instruction(insn),
            db_la_branch_target(insn, pc, regs));
    return 0;
}
''')
    binary = tmp / 'check'
    subprocess.run([os.environ.get('CC', 'cc'), '-std=c99', '-Wall', '-Wextra',
                    '-Werror', '-O2', '-include', 'stdint.h', '-I', str(tmp),
                    str(harness), str(machine / 'loongarch64/db_instruction.c'),
                    '-o', str(binary)], check=True)
    words = [int.from_bytes(data[i:i + 4], 'little') for i in range(0, len(data), 4)]
    result = subprocess.run([str(binary)], check=True, text=True, capture_output=True,
                            input=''.join(f'{word:x} {case[1]:x}\n'
                                          for word, case in zip(words, cases)))
    lines = result.stdout.splitlines()
    assert len(lines) == len(cases)
    for case, line in zip(cases, lines):
        flags, target = line.split()
        assert (int(flags), int(target, 16)) == case[2:], (case, line)
print(f'PASS: {len(cases)} assembled LoongArch debugger instruction cases')
