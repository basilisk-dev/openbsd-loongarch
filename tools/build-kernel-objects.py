#!/usr/bin/env python3
"""Compile the configured kernel objects and record unresolved integration work."""
import os
import argparse
from pathlib import Path
import re
import struct
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--config", choices=("BRINGUP", "SMP", "RAMDISK", "RAMDISK.DIAG", "GENERIC", "GENERIC.MP", "DRIVERS", "DRIVERS.GPU", "SERVICES", "DEBUGGER"), default="BRINGUP")
parser.add_argument("--profile", action="store_true", help="build a separate config -p profiling kernel")
args = parser.parse_args()
out = root / "build/kernel" / (args.config + (".PROF" if args.profile else ""))
log = root / ("build/kernel-objects.log" if args.config == "BRINGUP" and not args.profile else
              f"build/{args.config.lower()}{'.prof' if args.profile else ''}-kernel-objects.log")
subprocess.run(["python3", str(root / "tools/build-version.py"), "--config", args.config, *(["--profile"] if args.profile else [])], check=True)
swap = "swapbsd.o" if (out / "swapbsd.c").exists() else "swapgeneric.o"
with log.open("w") as stream:
    result = subprocess.run(["make", "-k", "-j" + os.environ.get("JOBS", "8"),
                             "objects", "ioconf.o", "param.o", swap, "vers.o"], cwd=out,
                            stdout=stream, stderr=subprocess.STDOUT)
if result.returncode:
    raise SystemExit(f"Kernel object compilation failed; inspect {log}")

makefile = (out / "Makefile").read_text().replace("\\\n", " ")
match = re.search(r"^OBJS=(.*)$", makefile, re.MULTILINE)
if not match:
    raise SystemExit("Generated Makefile has no OBJS list")
objects = match.group(1).split() + ["ioconf.o", "param.o", swap, "vers.o"]
for name in objects:
    data = (out / name).read_bytes()
    if (data[:7] != b"\x7fELF\x02\x01\x01" or
            struct.unpack_from("<HH", data, 16) != (1, 258)):
        raise SystemExit(f"Not a LoongArch ELF64 relocatable object: {name}")

# A relocatable link exposes unresolved symbols. It is NOT a bootable kernel.
subprocess.run(["ld.lld", "-r", "-m", "elf64loongarch", *objects,
                "-o", "kernel-core.o"], cwd=out, check=True)
symbols = subprocess.check_output(["llvm-nm", "--undefined-only", "kernel-core.o"],
                                  cwd=out, text=True)
(out / "unresolved.txt").write_text(symbols)
(out / "objects.txt").write_text("\n".join(objects) + "\n")
print(f"Compiled and verified {len(objects)} LoongArch kernel objects.")
print(f"Relocatable core has {len(symbols.splitlines())} unresolved symbols; "
      f"see {out / 'unresolved.txt'}")
print("This target performs only a relocatable link; 'make kernel' links the entry image.")
