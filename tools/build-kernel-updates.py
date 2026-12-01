#!/usr/bin/env python3
"""Apply current port overlays and rebuild a retained native kernel tree."""
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
stage = root/'build/kernel-updates'
if stage.exists(): shutil.rmtree(stage)
stage.mkdir()
shutil.copytree(root/'port/sys', stage/'sys')
shutil.copy2(root/'bootstrap/user/kernel-native-check.sh', stage/'kernel-check.sh')
(stage/'check.sh').write_text('''#!/bin/sh
set -eu
cp -Rp /mnt/sys/. /usr/src/sys/
exec /bin/sh /mnt/kernel-check.sh
''')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(root/'build/kernel-updates.img'), '--size-mib', '32'], check=True)
