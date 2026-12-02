#!/usr/bin/env python3
"""Stage pristine upstream libc/pthread regressions for a native world disk."""
import argparse
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, default=root/'build/base-regress-updates.img')
parser.add_argument('--install-native-libc', action='store_true',
                    help='install the validated libc build retained in the input guest before testing')
args = parser.parse_args()
stage = root/'build/base-regress-updates'
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()
for suite in ('libc', 'libpthread'):
    shutil.copytree(root/'upstream/openbsd-8.0/regress/lib'/suite,
                    stage/'regress/lib'/suite, symlinks=True)
shutil.copy2(root/'bootstrap/user/base-regress.sh', stage/'base-regress.sh')
shutil.copy2(root/'bootstrap/user/clang-resource-install.sh', stage/'clang-resource-install.sh')
install_libc = '''
test -s /native-libc-jump.tgz
(cd /usr/src/lib/libc && make NOMAN=yes MAKECONF=/etc/world-mk.conf install)
for library in /tmp/native-tools/usr/lib/libc.a /tmp/native-tools/usr/lib/libc_p.a /tmp/native-tools/usr/lib/libc.so.*; do
    test -f "$library"
    cmp "$library" "/usr/lib/${library##*/}"
done
echo BASE_REGRESS_NATIVE_LIBC_OK
''' if args.install_native_libc else ''
(stage/'check.sh').write_text('''#!/bin/sh
set -eu
mkdir -p /usr/src/regress
cp -Rp /mnt/regress/. /usr/src/regress/
/bin/sh /mnt/clang-resource-install.sh
''' + install_libc + '''exec /bin/sh /mnt/base-regress.sh
''')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source',
                str(stage), '--output', str(args.output),
                '--size-mib', '32'], check=True)
