#!/usr/bin/env python3
"""Build update media to resume a retained native Perl bootstrap."""
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
stage = root/'build/perl-updates'
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()
for name in ('comm', 'split'):
    shutil.copy2(root/'build/base-programs'/name/name, stage/name)
shutil.copy2(root/'bootstrap/user/perl-check.sh', stage/'perl-check.sh')
(stage/'check.sh').write_text('''#!/bin/sh
set -eu
cp -p /mnt/comm /mnt/split /usr/bin/
cp /mnt/perl-check.sh /etc/perl-check.sh
printf 'BUILDUSER=root\\nWOBJGROUP=wheel\\n' > /etc/perl-mk.conf
exec /bin/sh /etc/perl-check.sh
''')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(root/'build/perl-updates.img'), '--size-mib', '16'], check=True)
