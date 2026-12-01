#!/usr/bin/env python3
"""Check LoongArch gprof call decoding against assembler-produced instructions."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
with tempfile.TemporaryDirectory(prefix='gprof-loongarch-') as directory:
    out = Path(directory)
    (out/'calls.S').write_text(''' .text
bl 16
nop
bl -8
jirl $ra, $a0, 0
b 0
bl 8
bl 0
''')
    subprocess.run(['clang', '--target=loongarch64-unknown-openbsd', '-c',
                    str(out/'calls.S'), '-o', str(out/'calls.o')], check=True)
    subprocess.run(['llvm-objcopy', '-O', 'binary', '--only-section=.text',
                    str(out/'calls.o'), str(out/'calls.bin')], check=True)
    data = (out/'calls.bin').read_bytes()
    assert len(data) == 28
    (out/'gprof.h').write_text('''#include <stddef.h>
typedef struct { unsigned long value; } nltype;
extern unsigned long s_lowpc, s_highpc;
extern unsigned char *textspace;
nltype *nllookup(unsigned long);
void addarc(nltype *, nltype *, long);
void findcall(nltype *, unsigned long, unsigned long);
''')
    (out/'check.c').write_text('''#include "gprof.h"
#include <assert.h>
unsigned char instructions[] = {BYTES};
unsigned char *textspace = instructions;
unsigned long s_lowpc = 0x1000, s_highpc = 0x101c;
nltype symbols[] = {{0x1000}, {0x1010}, {0x1018}};
unsigned int calls, seen;
nltype *nllookup(unsigned long address) {
    for (int i = 2; i >= 0; i--)
        if (address >= symbols[i].value) return &symbols[i];
    return NULL;
}
void addarc(nltype *parent, nltype *child, long count) {
    assert(parent == &symbols[0] && count == 0);
    calls++; seen |= 1U << (child - symbols);
}
int main(void) {
    findcall(&symbols[0], 0, 0x2000);
    assert(calls == 3 && seen == 7);
    calls = seen = 0;
    findcall(&symbols[0], 0x1001, 0x101a);
    assert(calls == 1 && seen == 1);
    calls = seen = 0;
    findcall(&symbols[0], 0x101b, 0x101c);
    findcall(&symbols[0], 0x101c, 0x1000);
    textspace = NULL;
    findcall(&symbols[0], 0, 0x2000);
    assert(calls == 0);
    return 0;
}
'''.replace('BYTES', ','.join(str(byte) for byte in data)))
    subprocess.run(['cc', '-Wall', '-Wextra', '-Werror', '-I'+str(out),
                    str(root/'port/usr.bin/gprof/loongarch64.c'),
                    str(out/'check.c'), '-o', str(out/'check')], check=True)
    subprocess.run([str(out/'check')], check=True)
print('GPROF_LOONGARCH_OK: assembled forward/backward/self calls, noncalls and bounds')
