#!/usr/bin/env python3
"""Run the release version generator with non-login Linux user discovery."""
import os
import argparse
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--config", choices=("BRINGUP", "SMP", "RAMDISK", "RAMDISK.DIAG", "GENERIC", "GENERIC.MP", "DRIVERS", "DRIVERS.GPU", "SERVICES", "DEBUGGER"), default="BRINGUP")
parser.add_argument("--profile", action="store_true", help="build a separate config -p profiling kernel")
args = parser.parse_args()
source = root / "upstream/openbsd-8.0/sys/conf/newvers.sh"
out = root / "build/kernel" / (args.config + (".PROF" if args.profile else ""))
script = source.read_text()
# logname requires a login session, which API/CI shells need not have.
# Keep release identity and all version formatting in the upstream generator.
if script.count("`logname`") != 1:
    raise SystemExit("Unexpected release newvers.sh user-discovery expression")
host_script = out / "newvers-host.sh"
host_script.write_text(script.replace("`logname`", "`id -un`"))
env = os.environ.copy()
env["PWD"] = str(out)
subprocess.run(["sh", str(host_script)], cwd=out, env=env, check=True)
print(f"Generated release version metadata: {out / 'vers.c'}")
