#!/usr/bin/env python3
"""Overlay the architecture onto pristine release sources and run config(8)."""
import argparse
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--config", choices=("BRINGUP", "SMP", "RAMDISK", "RAMDISK.DIAG", "GENERIC", "GENERIC.MP", "DRIVERS", "DRIVERS.GPU", "SERVICES", "DEBUGGER"), default="BRINGUP")
parser.add_argument("--profile", action="store_true", help="build a separate config -p profiling kernel")
args = parser.parse_args()
source = root / "upstream/openbsd-8.0/sys"
overlay = root / "build/sys"
out = root / "build/kernel" / (args.config + (".PROF" if args.profile else ""))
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


def merged_directory(original, adapted, destination):
    # Expand only known upstream links; never write through them.
    if destination.is_symlink():
        if destination.resolve() != original.resolve():
            raise SystemExit(f"Unexpected source overlay: {destination}")
        destination.unlink()
    destination.mkdir(exist_ok=True)
    names = {path.name for path in original.iterdir()} if original.is_dir() else set()
    names |= {path.name for path in adapted.iterdir()}
    for name in sorted(names):
        upstream_path, port_path, output = original / name, adapted / name, destination / name
        if port_path.is_dir():
            merged_directory(upstream_path, port_path, output)
        else:
            target = port_path if port_path.exists() else upstream_path
            # A removed port overlay must return to the pristine source too.
            # Only replace links to one of these two known source locations.
            if (output.is_symlink() and
                    output.resolve() in (upstream_path.resolve(), port_path.resolve()) and
                    output.resolve() != target.resolve()):
                output.unlink()
            link(target, output)


for path in source.iterdir():
    if path.name != "arch":
        adapted = root / "port/sys" / path.name
        if path.is_dir() and adapted.is_dir():
            merged_directory(path, adapted, overlay / path.name)
        else:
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
subprocess.run([str(root / "build/host/config/config"), *(["-p"] if args.profile else []), "-s", str(overlay),
                "-b", str(out),
                str(overlay / "arch/loongarch64/conf" / args.config)], check=True)
print(f"Generated LoongArch {args.config} configuration: {out}")
