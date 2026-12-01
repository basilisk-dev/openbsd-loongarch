#!/usr/bin/env python3
"""Build release crunchgen on the Linux host for LoongArch ELF64 objects."""
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent.parent
source = root / 'upstream/openbsd-8.0/usr.sbin/crunchgen'
out = root / 'build/host/crunchgen'
out.mkdir(parents=True, exist_ok=True)
with (out / 'crunched_skel.c').open('w') as generated:
    subprocess.run(['sh', str(source / 'mkskel.sh'),
                    str(source / 'crunched_main.c')], stdout=generated, check=True)
sources = [root / 'port/usr.sbin/crunchgen/crunchgen.c'] + [source / name for name in
           ('crunchide.c', 'elf_hide.c', 'mangle.c')]
subprocess.run(['cc', '-O2', '-include',
                str(root / 'tools/host/crunchgen-compat.h'),
                *map(str, sources), str(out / 'crunched_skel.c'),
                '-lbsd', '-o', str(out / 'crunchgen')], check=True)
print(out / 'crunchgen')
