#!/usr/bin/env python3
"""Build the authenticated release's parser generator for the Linux host."""
import os
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
out = root/'build/host/yacc'
out.mkdir(parents=True, exist_ok=True)
source = root/'upstream/openbsd-8.0/usr.bin/yacc'
subprocess.run([os.environ.get('HOSTCC', 'cc'), '-O2', '-D_GNU_SOURCE',
    '-include', str(root/'tools/host/yacc/compat.h'),
    *map(str, sorted(source.glob('*.c'))), '-lbsd', '-o', str(out/'yacc.new')], check=True)
(out/'yacc.new').replace(out/'yacc')
print(out/'yacc')
