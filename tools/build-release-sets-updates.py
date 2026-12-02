#!/usr/bin/env python3
"""Prepare installation archive generation for a successfully staged guest disk."""
import argparse
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--stage-log', type=Path, required=True)
parser.add_argument('--output', type=Path, default=root/'build/release-sets-updates.img')
args = parser.parse_args()
log = args.stage_log.read_bytes()
for marker in (b'RELEASE_KERNEL_RELINK_OK:', b'RELEASE_STAGE_OK:',
               b'syncing disks... done', b'Attempting to power down...'):
    if marker not in log:
        parser.error('release stage log is missing ' + marker.decode())
if b'RELEASE_STAGE_FAILED:' in log or b'panic:' in log:
    parser.error('release stage log contains a failure')
stage = root/'build/release-sets-updates'
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()
shutil.copy2(root/'bootstrap/user/release-sets.sh', stage/'release-sets.sh')
(stage/'check.sh').write_text('''#!/bin/sh
set -eu
exec /bin/sh /mnt/release-sets.sh
''')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
                '--output', str(args.output), '--size-mib', '32'], check=True)
