#!/usr/bin/env python3
"""Build release make(1) for the Linux cross-build host."""
import os
from pathlib import Path
import re
import subprocess
root = Path(__file__).resolve().parent.parent
src = root / 'upstream/openbsd-8.0/usr.bin/make'
util = root / 'upstream/openbsd-8.0/lib/libutil'
out = root / 'build/host/make'
out.mkdir(parents=True, exist_ok=True)
flags = [os.environ.get('HOSTCC', 'cc'), '-O2', '-g', '-D_GNU_SOURCE',
         '-DMAKE_BSIZE=256', '-DDEFMAXJOBS=4', '-include',
         str(root / 'tools/host/make/compat.h'),
         '-I'+str(src), '-I'+str(src/'lst.lib'), '-I'+str(util), '-I'+str(out)]
def run(args, **kwargs):
    return subprocess.run(args, cwd=out, check=True, **kwargs)
run(flags + [str(src/n) for n in ['generate.c', 'stats.c', 'memory.c']] +
    [str(util/'ohash.c'), '-lbsd', '-o', 'generate'])
for name, mode, size in [('var', 1, 36), ('cond', 2, 65), ('node', 3, 0)]:
    with (out / (name+'hashconsts.h')).open('w') as stream:
        run([str(out/'generate'), str(mode), str(size)], stdout=stream)
def sources(makefile):
    text = makefile.read_text().replace('\\\n', ' ')
    return [makefile.parent / name for line in text.splitlines()
            if re.match(r'SRCS[+]?=', line)
            for name in line.split('=', 1)[1].split()]
files = sources(src/'Makefile') + sources(src/'lst.lib/Makefile.inc')
# Avoid the glibc sigset() name collision in the host-only source copy.
job = out / 'job.c'
job_text = re.sub(r'\bsigset\b', 'make_sigset', (src/'job.c').read_text())
job_text = re.sub(r'sys_signame\[([^]]+)\]', r'strsignal(\1)', job_text)
job.write_text(job_text)
files = [job if p.name == 'job.c' else p for p in files]
files.append(root/'upstream/openbsd-8.0/lib/libc/stdlib/getopt_long.c')
run(flags + list(map(str, files)) + [str(util/'ohash.c'), '-lbsd', '-o', 'make.new'])
(out/'make.new').replace(out/'make')
print(out/'make')
