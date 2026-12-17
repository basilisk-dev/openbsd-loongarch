#!/usr/bin/env python3
"""Apply current port overlays and rebuild a retained native kernel tree."""
import argparse
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--config', choices=('BRINGUP', 'RAMDISK', 'RAMDISK.DIAG', 'GENERIC', 'GENERIC.MP', 'DRIVERS', 'DRIVERS.GPU', 'SERVICES', 'DEBUGGER'), default='BRINGUP')
parser.add_argument('--output', type=Path, help='new update image path; use a distinct path while an older payload is mounted')
parser.add_argument('--profile', action='store_true', help='build a separate GENERIC[.MP].PROF kernel')
args = parser.parse_args()
if args.profile and args.config not in ('GENERIC', 'GENERIC.MP'):
    parser.error('--profile requires GENERIC or GENERIC.MP')
name = {'BRINGUP': 'kernel-updates', 'RAMDISK': 'ramdisk-kernel-updates', 'RAMDISK.DIAG': 'ramdisk-diag-kernel-updates', 'GENERIC': 'generic-kernel-updates', 'GENERIC.MP': 'generic-mp-kernel-updates', 'DRIVERS': 'drivers-kernel-updates', 'DRIVERS.GPU': 'drivers-gpu-kernel-updates', 'SERVICES': 'services-kernel-updates', 'DEBUGGER': 'debugger-kernel-updates'}[args.config]
if args.profile:
    name += '-profile'
output = args.output or root/'build'/f'{name}.img'
stage = root/'build'/(name if args.output is None else output.stem + '-stage')
if stage.exists(): shutil.rmtree(stage)
stage.mkdir()
shutil.copytree(root/'port/sys', stage/'sys')
shutil.copy2(root/'bootstrap/user/kernel-native-check.sh', stage/'kernel-check.sh')
(stage/'check.sh').write_text(f'''#!/bin/sh
set -eu
# Guest objects can be newer than changed files copied from the host.
# Compare before copying; only changed source content needs a fresh timestamp.
changed=$(mktemp /tmp/kernel-overlay.XXXXXXXX)
find /mnt/sys -type f | while IFS= read -r source; do
    target=/usr/src/sys/${{source#/mnt/sys/}}
    if ! cmp -s "$source" "$target"; then
        printf '%s\\n' "$target"
    fi
done > "$changed"
cp -Rp /mnt/sys/. /usr/src/sys/
while IFS= read -r target; do
    touch "$target"
done < "$changed"
rm -f "$changed"
exec /bin/sh /mnt/kernel-check.sh {args.config}{' --profile' if args.profile else ''}
''')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(output), '--size-mib', '32'], check=True)
