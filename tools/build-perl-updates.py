#!/usr/bin/env python3
"""Build update media to resume a retained native Perl bootstrap."""
import argparse
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
mode = parser.add_mutually_exclusive_group()
mode.add_argument('--resume-build', action='store_true',
    help='resume configured Perl and repair stale Encode makefiles without reconfiguration')
mode.add_argument('--validate-only', action='store_true',
    help='validate and export an already installed Perl without recompilation')
args = parser.parse_args()
name = 'perl-export' if args.validate_only else 'perl-resume' if args.resume_build else 'perl-updates'
stage = root/'build'/name
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()
for program in ('comm', 'split', 'pax'):
    shutil.copy2(root/'build/base-programs'/program/program, stage/program)
shutil.copy2(root/'build/libz/libz.a', stage/'libz.a')
for script in ('perl-check.sh', 'perl-validate.sh'):
    shutil.copy2(root/'bootstrap/user'/script, stage/script)
(stage/'check.sh').write_text('''#!/bin/sh
set -eu
cp -p /mnt/comm /mnt/split /mnt/pax /usr/bin/
cp -p /mnt/libz.a /usr/lib/libz.a
cp /mnt/perl-check.sh /mnt/perl-validate.sh /etc/
printf 'BUILDUSER=root\\nWOBJGROUP=wheel\\n' > /etc/perl-mk.conf
exec /bin/sh /etc/SCRIPT
'''.replace('SCRIPT', 'perl-validate.sh' if args.validate_only else 'perl-check.sh --resume-build' if args.resume_build else 'perl-check.sh'))
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(root/'build'/f'{name}.img'), '--size-mib', '16'], check=True)
