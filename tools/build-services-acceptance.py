#!/usr/bin/env python3
"""Bundle existing service checks for one disposable installed-guest run."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
if args.output.exists():
    parser.error('output must not already exist')
args.output.mkdir(parents=True)
checks = (
    ('basic', 'services-check.sh'),
    ('bridges', 'services-bridge-check.sh'),
    ('wg', 'services-wg-check.sh'),
    ('softraid', 'services-softraid-check.sh'),
    ('filesystems', 'services-filesystem-check.sh'),
    ('quota', 'services-quota-check.sh'),
)
fixtures = {
    'wg/Makefile': root/'upstream/openbsd-8.0/regress/sys/net/wg/Makefile',
    'softraid/Makefile': root/'upstream/openbsd-8.0/regress/sys/dev/softraid/Makefile',
    'filesystems/fuse-mount.c': root/'upstream/openbsd-8.0/regress/lib/libfuse/fuse-mount.c',
    'quota/services-quota-check.c': root/'bootstrap/user/services-quota-check.c',
}
script = '''#!/bin/sh
# Use only with a disposable installed guest: the component checks modify
# test interfaces and virtual disks, and softraid cleanup detaches volumes.
set -eu
: "${CHECK_HTTP_ROOT:?missing fixture server}"
fixture_root=$CHECK_HTTP_ROOT
work=$(mktemp -d /tmp/services-acceptance.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
'''
for phase, name in checks:
    destination = args.output/phase/'check.sh'
    destination.parent.mkdir()
    shutil.copyfile(root/'bootstrap/user'/name, destination)
    subprocess.run(['sh', '-n', str(destination)], check=True)
    digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    script += f'''ftp -V -o "$work/{phase}.sh" "$fixture_root/{phase}/check.sh"
test "$(sha256 -q "$work/{phase}.sh")" = {digest}
printf 'SERVICES_BUNDLE_BEGIN: {phase}\\n'
CHECK_HTTP_ROOT="$fixture_root/{phase}" /bin/sh "$work/{phase}.sh"
printf 'SERVICES_BUNDLE_DONE: {phase}\\n'
'''
for name, source in fixtures.items():
    shutil.copyfile(source, args.output/name)
script += "printf 'SERVICES_BUNDLE_OK\\n'\n"
(args.output/'check.sh').write_text(script)
subprocess.run(['sh', '-n', str(args.output/'check.sh')], check=True)
print('SERVICES_BUNDLE_READY:', args.output, 'six existing checks; runtime pending')
