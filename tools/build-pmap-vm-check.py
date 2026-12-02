#!/usr/bin/env python3
"""Generate a native VM regression script for the installed guest checker."""
from pathlib import Path

root = Path(__file__).resolve().parent.parent
source = (root/'bootstrap/user/pmap-vm-check.c').read_text()
script = '''set -eu
work=$(mktemp -d /tmp/pmap-vm.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
cat > check.c <<'SOURCE_END'
''' + source + '''SOURCE_END
cc -O2 -Wall -Wextra -Werror check.c -o check
./check
'''
output = root/'build/pmap-vm-check.sh'
output.write_text(script)
print(output)
