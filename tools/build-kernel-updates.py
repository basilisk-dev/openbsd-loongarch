#!/usr/bin/env python3
"""Apply current port overlays and rebuild a retained native kernel tree."""
import argparse
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--config', choices=('BRINGUP', 'RAMDISK', 'GENERIC', 'GENERIC.MP', 'DRIVERS', 'DRIVERS.GPU'), default='BRINGUP')
args = parser.parse_args()
name = {'BRINGUP': 'kernel-updates', 'RAMDISK': 'ramdisk-kernel-updates', 'GENERIC': 'generic-kernel-updates', 'GENERIC.MP': 'generic-mp-kernel-updates', 'DRIVERS': 'drivers-kernel-updates', 'DRIVERS.GPU': 'drivers-gpu-kernel-updates'}[args.config]
stage = root/'build'/name
if stage.exists(): shutil.rmtree(stage)
stage.mkdir()
shutil.copytree(root/'port/sys', stage/'sys')
shutil.copy2(root/'bootstrap/user/kernel-native-check.sh', stage/'kernel-check.sh')
(stage/'check.sh').write_text(f'''#!/bin/sh
set -eu
cp -Rp /mnt/sys/. /usr/src/sys/
exec /bin/sh /mnt/kernel-check.sh {args.config}
''')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(root/'build'/f'{name}.img'), '--size-mib', '32'], check=True)
