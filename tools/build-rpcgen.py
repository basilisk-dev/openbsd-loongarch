#!/usr/bin/env python3
"""Build the release RPC generator on Linux and generate target RPC headers."""
import os
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
src = root/'upstream/openbsd-8.0'
out = root/'build/host/rpcgen'
out.mkdir(parents=True, exist_ok=True)
subprocess.run([os.environ.get('HOSTCC', 'cc'), '-std=gnu11', '-O2', '-D_GNU_SOURCE',
                '-include', str(root/'tools/host/make/compat.h'),
                '-I/usr/include/tirpc', *map(str, sorted((src/'usr.bin/rpcgen').glob('*.c'))),
                '-lbsd', '-o', str(out/'rpcgen')], check=True)
headers = root/'build/user-sysroot/usr/include/rpcsvc'
if headers.is_symlink():
    headers.unlink()
headers.mkdir(parents=True, exist_ok=True)
for header in (src/'include/rpcsvc').glob('*.h'):
    target = headers/header.name
    if not target.exists():
        target.symlink_to(header)
for source in (src/'lib/librpcsvc').glob('*.x'):
    target = headers/(source.stem+'.h')
    temporary = out/(source.stem+'.h')
    temporary.unlink(missing_ok=True)
    subprocess.run([str(out/'rpcgen'), '-C', '-h', str(source), '-o', str(temporary)], check=True)
    target.write_bytes(temporary.read_bytes())
print(headers)
