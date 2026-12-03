#!/usr/bin/env python3
"""Build a read-only FFS1/FFS2 artifact extractor using release disk-format headers."""
import os
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
out = root/'build/host/ffs-cat'
out.parent.mkdir(parents=True, exist_ok=True)
subprocess.run([os.environ.get('HOSTCC', 'cc'), '-O2', '-g', '-Wall', '-Wextra',
    '-Wno-unused-parameter', '-D_GNU_SOURCE', '-include',
    str(root/'tools/host/makefs/compat.h'), '-I', str(root/'build/host/makefs/include'),
    str(root/'tools/host/makefs/ffs-cat.c'), '-o', str(out)], check=True)
print(out)
