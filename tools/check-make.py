#!/usr/bin/env python3
"""Check host make against release libc rules and dependency execution."""
from pathlib import Path
import subprocess
import tempfile
root = Path(__file__).resolve().parent.parent
make = root / 'build/host/make/make'
mk = root / 'upstream/openbsd-8.0/share/mk'
libc = root / 'upstream/openbsd-8.0/lib/libc'
with tempfile.TemporaryDirectory(prefix='loong-make-') as tmp:
    work = Path(tmp)
    rules = work / 'libc.mk'
    rules.write_text(f'''LIBCSRCDIR={libc}
MACHINE=riscv64
MACHINE_ARCH=riscv64
MACHINE_CPU=riscv64
.include <bsd.own.mk>
.include "${{LIBCSRCDIR}}/Makefile.inc"
RESOLVED_SRCS:=${{SRCS}}
RESOLVED_ASM:=${{ASM}}
''')
    command = [str(make), '-r', '-m', str(mk), '-f', str(rules)]
    sources = subprocess.check_output(command + ['-V', 'RESOLVED_SRCS'], cwd=work, text=True).split()
    assert {'init.c', 'malloc.c', 'printf.c', 'setjmp.S', 'w_open.c'} <= set(sources), sources
    assert len(sources) > 700, len(sources)
    asm = subprocess.check_output(command + ['-V', 'RESOLVED_ASM'], cwd=work, text=True).split()
    assert {'mmap.o', 'reboot.o', 'execve.o'} <= set(asm), asm
    (root / 'build/host/make/libc-source-list.txt').write_text('\n'.join(sources)+'\n')
    rules.write_text('''NAMES=one two
all: result
.for item in ${NAMES}
${item}:
\tprintf '%s\\n' ${.TARGET} > ${.TARGET}
.endfor
result: ${NAMES}
\tcat ${.ALLSRC} > ${.TARGET}
''')
    subprocess.run(command + ['-j', '2', 'all'], cwd=work, check=True)
    assert (work / 'result').read_text() == 'one\ntwo\n'
    before = (work / 'result').stat().st_mtime_ns
    subprocess.run(command + ['all'], cwd=work, check=True)
    assert (work / 'result').stat().st_mtime_ns == before
    rules.write_text(".PHONY: one two\none two:\n\t@printf '%s:%s\\n' ${.TARGET} ${VALUE}\n")
    parsed = subprocess.check_output(command + ['one', 'VALUE=checked', 'two'],
        cwd=work, text=True, timeout=10)
    assert parsed == 'one:checked\ntwo:checked\n', parsed
    parsed = subprocess.check_output(command + ['one', '-j', '1', 'VALUE=interspersed', 'two'],
        cwd=work, text=True, timeout=10)
    assert parsed == 'one:interspersed\ntwo:interspersed\n', parsed
print(f'PASS: release libc source selection ({len(sources)} sources), parallel dependencies, timestamps, mixed targets/options/assignments')
