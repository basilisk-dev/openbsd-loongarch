#!/usr/bin/env python3
"""Overlay the architecture onto pristine release sources and run config(8)."""
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent.parent
source = root / "upstream/openbsd-8.0/sys"
overlay = root / "build/sys"
out = root / "build/kernel/BRINGUP"
if not source.is_dir():
    raise SystemExit("Run make source first")
overlay.mkdir(parents=True, exist_ok=True)
(overlay / "arch").mkdir(exist_ok=True)
out.mkdir(parents=True, exist_ok=True)


def link(target, path):
    if path.is_symlink() and path.resolve() == target.resolve():
        return
    if path.exists() or path.is_symlink():
        raise SystemExit(f"Refusing to overwrite {path}")
    path.symlink_to(target)


for path in source.iterdir():
    if path.name != "arch":
        link(path, overlay / path.name)
for path in (source / "arch").iterdir():
    link(path, overlay / "arch" / path.name)
# Keep the GNU make bootstrap template out of the native source overlay.
arch = overlay / "arch/loongarch64"
port_arch = root / "port/sys/arch/loongarch64"
if arch.is_symlink():
    if arch.resolve() != port_arch.resolve():
        raise SystemExit(f"Unexpected architecture overlay: {arch}")
    arch.unlink()
arch.mkdir(exist_ok=True)
for path in port_arch.iterdir():
    if path.name != "conf":
        link(path, arch / path.name)
(arch / "conf").mkdir(exist_ok=True)
for path in (port_arch / "conf").iterdir():
    target = root / "tools/host/kernel/Makefile.loongarch64" if path.name == "Makefile.loongarch64" else path
    link(target, arch / "conf" / path.name)
subprocess.run([str(root / "build/host/config/config"), "-s", str(overlay),
                "-b", str(out),
                str(overlay / "arch/loongarch64/conf/BRINGUP")], check=True)
print(f"Generated LoongArch BRINGUP configuration: {out}")
