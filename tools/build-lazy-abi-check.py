#!/usr/bin/env python3
"""Generate a native lazy-resolver argument and threaded-call check."""
from pathlib import Path

root = Path(__file__).resolve().parent.parent
script = '''set -eu
work=$(mktemp -d /tmp/lazy-abi.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
'''
for name in ('lazy-abi-library.c', 'lazy-abi-check.c'):
    script += f"cat > {name} <<'SOURCE_END'\n" + (
        root/'bootstrap/user'/name).read_text() + '\nSOURCE_END\n'
script += '''cc -O2 -fPIC -shared -Wl,-z,lazy -Wl,-soname,liblazyabi.so.1.0 \
    lazy-abi-library.c -o liblazyabi.so.1.0
cc -O2 lazy-abi-check.c -L. -Wl,-rpath,"$work" -llazyabi -lpthread \
    -Wl,-z,lazy -o lazy-abi-check
readelf -d lazy-abi-check > dynamic-tags
if grep -Eq 'BIND_NOW|FLAGS.*NOW' dynamic-tags; then
    echo 'unexpected eager binding in lazy ABI fixture'
    exit 1
fi
# Each process starts with unresolved PLT slots. Repeat with fresh ASLR layouts.
for iteration in 1 2 3 4 5; do
    ./lazy-abi-check
done
# Eager binding must preserve the same calling convention too.
LD_BIND_NOW=1 ./lazy-abi-check
echo LAZY_ABI_CHECK_OK
'''
output = root/'build/lazy-abi-check.sh'
output.write_text(script)
print(output)
