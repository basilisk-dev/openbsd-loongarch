#!/usr/bin/env python3
"""Stage data for native installer image-tool builds on the retained source disk."""
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
stage = root / 'build/installer-support-updates'
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()
for name in ('termtypes', 'zoneinfo'):
    shutil.copytree(root / 'upstream/openbsd-8.0/share' / name,
                    stage / 'share' / name, symlinks=True,
                    ignore=shutil.ignore_patterns('CVS'))
shutil.copy2(root / 'port/etc/etc.loongarch64/disktab', stage / 'disktab')
shutil.copy2(root / 'build/bsd.ramdisk.native', stage / 'bsd.ramdisk')
shutil.copy2(root / 'build/base-programs/pax/pax', stage / 'pax')
shutil.copy2(root / 'bootstrap/user/installer-support-check.sh', stage / 'check.sh')
subprocess.run(['python3', str(root / 'tools/build-root-image.py'), '--source',
                str(stage), '--output', str(root / 'build/installer-support-updates.img'),
                '--size-mib', '64'], check=True)
