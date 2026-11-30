#!/usr/bin/env python3
"""Link the PIC libc selection using release exports and target program headers."""
import os
from pathlib import Path
import re
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
source = root/'upstream/openbsd-8.0/lib/libc'
out = root/'build/libc-pic'
exports = []
requested = set()
for path in (source/'Symbols.list', root/'port/lib/libc/arch/loongarch64/Symbols.list'):
    for line in path.read_text().splitlines():
        exports.append('\t'+line+(';' if re.match(r'^[._a-zA-Z]',line) else ''))
        if re.fullmatch(r'[._a-zA-Z][._a-zA-Z0-9]*', line):
            requested.add(line)
(out/'Symbols.map').write_text('{\nglobal:\n'+'\n'.join(exports)+'\nlocal:\n\t*;\n};\n')
version = dict(re.findall(r'^(major|minor)=(\d+)', (source/'shlib_version').read_text(), re.M))
soname = 'libc.so.'+version['major']+'.'+version['minor']
objects = sorted(set((out/'objects.txt').read_text().split()))
cmd = [os.environ.get('LD_LLD','ld.lld'), '-m','elf64loongarch','--no-relax',
    '--shared','-z','initfirst','-z','now','--no-undefined','--undefined-version','-soname',soname,'--version-script='+str(out/'Symbols.map'),
    '-T','bootstrap/user/shared.ld', *[str(out/name) for name in objects],
    'build/compiler-rt/libcompiler_rt.a', '-o',str(out/soname)]
with (out/'link.log').open('w') as log:
    result = subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
if result.returncode:
    raise SystemExit('shared libc link failed; see build/libc-pic/link.log')
# The common export list includes helpers selected only on other architectures.
# Keep an explicit report instead of concealing the effect of undefined-version.
symbols = subprocess.check_output(['llvm-nm', '--defined-only', '--extern-only',
    '--format=posix', str(out/soname)], text=True)
defined = {line.split()[0] for line in symbols.splitlines() if line.split()}
(out/'unprovided-exports.txt').write_text('\n'.join(sorted(requested-defined))+'\n')
subprocess.run(['python3', 'tools/check-elf-layout.py', str(out/soname)], check=True)
print(out/soname)
