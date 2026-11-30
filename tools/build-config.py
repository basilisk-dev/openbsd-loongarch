#!/usr/bin/env python3
"""Build the release config(8) bootstrap mode for a Linux development host."""
import os
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent.parent
source = root / "upstream/openbsd-8.0/usr.sbin/config"
out = root / "build/host/config"
out.mkdir(parents=True, exist_ok=True)
if not (source / "gram.y").exists():
    raise SystemExit("Run make source first")


def run(args):
    subprocess.run(args, cwd=out, check=True)


run(["bison", "-y", "-d", "-o", "gram.c", str(source / "gram.y")])
run(["flex", "-o", "scan.c", str(source / "scan.l")])
names = "files hash main mkheaders mkioconf mkmakefile mkswap pack sem util"
run([os.environ.get("HOSTCC", "cc"), "-O2", "-g", "-std=gnu11",
     "-D_GNU_SOURCE", "-DMAKE_BOOTSTRAP", "-include",
     str(root / "tools/host/compat.h"), "-I", str(source), "-I", str(out),
     *[str(source / (name + ".c")) for name in names.split()],
     "gram.c", "scan.c", "-lbsd", "-o", "config"])
print(out / "config")
