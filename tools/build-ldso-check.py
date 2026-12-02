#!/usr/bin/env python3
"""Package pristine upstream dynamic-loader regressions for an installed guest."""
import argparse
import hashlib
from pathlib import Path
import shutil
import tarfile

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--loader', type=Path,
                    help='install this candidate loader on a disposable guest disk before testing')
parser.add_argument('--output', type=Path, default=root / 'build/ldso-check.sh')
args = parser.parse_args()
source = root / 'upstream/openbsd-8.0/regress/libexec/ld.so'
payload = root / 'build/ldso-check-files'
payload.mkdir(exist_ok=True)
archive = payload / 'ldso-regress.tgz'
with tarfile.open(archive, 'w:gz') as tar:
    tar.add(source, arcname='ld.so')
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
script = '''set -eu
work=$(mktemp -d /tmp/ldso-regress.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
ftp -V -o sources.tgz "$CHECK_HTTP_ROOT/ldso-regress.tgz"
test "$(sha256 -q sources.tgz)" = DIGEST
tar -xzf sources.tgz
cd ld.so
log=/var/regress/ldso.log
mkdir -p /var/regress
: > "$log"
status=0
make -k REGRESS_FULL=yes REGRESS_FAIL_EARLY=no REGRESS_LOG="$log" all || status=$?
cat "$log"
if test "$status" -ne 0 || grep -Eq '^(FAIL|XPASS) ' "$log" || ! grep -q '^SUCCESS ' "$log"; then
    echo LDSO_REGRESS_FAILED
    exit 1
fi
echo LDSO_REGRESS_OK
'''.replace('DIGEST', digest)
if args.loader:
    shutil.copy2(args.loader, payload / 'ld.so')
    loader_digest = hashlib.sha256((payload / 'ld.so').read_bytes()).hexdigest()
    script = f'''set -eu
ftp -V -o /tmp/ld.so.candidate "$CHECK_HTTP_ROOT/ld.so"
test "$(sha256 -q /tmp/ld.so.candidate)" = {loader_digest}
install -m 555 /tmp/ld.so.candidate /usr/libexec/ld.so
/bin/echo CANDIDATE_LOADER_INSTALLED
''' + script
output = args.output
output.write_text(script)
print(output)
print('Serve with --check-files', payload)
