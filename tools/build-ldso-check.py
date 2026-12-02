#!/usr/bin/env python3
"""Package pristine upstream dynamic-loader regressions for an installed guest."""
import hashlib
from pathlib import Path
import tarfile

root = Path(__file__).resolve().parent.parent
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
output = root / 'build/ldso-check.sh'
output.write_text(script)
print(output)
print('Serve with --check-files', payload)
