#!/usr/bin/env python3
"""Stage native tools, kernel and release inputs for installer root assembly."""
from pathlib import Path
import argparse
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--kernel', type=Path, default=root / 'build/bsd.ramdisk.native')
parser.add_argument('--native-tools', action='store_true',
                    help='use image tools and data installed by the completed native world')
parser.add_argument('--output', type=Path, default=root / 'build/installer-assembly-updates.img')
args = parser.parse_args()
stage = root / 'build/installer-assembly-updates'
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()
if args.native_tools:
    (stage / 'native-world').write_text('Use installed native world image tools.\n')
else:
    shutil.copy2(root / 'build/native-installer-support.tar', stage / 'support.tar')
    shutil.copy2(root / 'build/base-programs/pax/pax', stage / 'pax')
shutil.copy2(args.kernel, stage / 'bsd.ramdisk')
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
                str(stage), '--output', str(args.output),
                '--size-mib', '64'], check=True)
