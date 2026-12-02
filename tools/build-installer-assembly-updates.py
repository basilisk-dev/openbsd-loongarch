#!/usr/bin/env python3
"""Stage native tools, kernel and release inputs for installer root assembly."""
from pathlib import Path
import argparse
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--kernel', type=Path, default=root / 'build/bsd.ramdisk.native')
args = parser.parse_args()
stage = root / 'build/installer-assembly-updates'
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()
shutil.copy2(root / 'build/native-installer-support.tar', stage / 'support.tar')
shutil.copy2(args.kernel, stage / 'bsd.ramdisk')
shutil.copy2(root / 'build/base-programs/pax/pax', stage / 'pax')
shutil.copytree(root / 'port/distrib/loongarch64', stage / 'loongarch64')
shutil.copytree(root / 'upstream/openbsd-8.0/share/termtypes', stage / 'termtypes',
                ignore=shutil.ignore_patterns('CVS'))
shutil.copy2(root / 'port/etc/etc.loongarch64/disktab', stage / 'disktab')
shutil.copy2(root / 'upstream/openbsd-8.0/lib/libcrypto/cert.pem', stage / 'cert.pem')
shutil.copy2(root / 'upstream/openbsd-8.0/etc/signify/openbsd-80-base.pub', stage / 'openbsd-80-base.pub')
devices = stage / 'makedev'
devices.mkdir()
for name in ('MAKEDEV.mi', 'MAKEDEV.sub', 'MAKEDEV.common'):
    shutil.copy2(root / 'upstream/openbsd-8.0/etc' / name, devices / name)
shutil.copy2(root / 'port/etc/etc.loongarch64/MAKEDEV.md', devices / 'MAKEDEV.md')
shutil.copy2(root / 'bootstrap/user/installer-assembly-check.sh', stage / 'check.sh')
subprocess.run(['python3', str(root / 'tools/build-root-image.py'), '--source',
                str(stage), '--output', str(root / 'build/installer-assembly-updates.img'),
                '--size-mib', '64'], check=True)
