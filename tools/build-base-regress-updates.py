#!/usr/bin/env python3
"""Stage pristine upstream libc/pthread regressions for a native world disk."""
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
stage = root/'build/base-regress-updates'
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()
for suite in ('libc', 'libpthread'):
    shutil.copytree(root/'upstream/openbsd-8.0/regress/lib'/suite,
                    stage/'regress/lib'/suite, symlinks=True)
shutil.copy2(root/'bootstrap/user/base-regress.sh', stage/'base-regress.sh')
(stage/'check.sh').write_text('''#!/bin/sh
set -eu
mkdir -p /usr/src/regress
cp -Rp /mnt/regress/. /usr/src/regress/
exec /bin/sh /mnt/base-regress.sh
''')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source',
                str(stage), '--output', str(root/'build/base-regress-updates.img'),
                '--size-mib', '32'], check=True)
