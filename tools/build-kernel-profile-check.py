#!/usr/bin/env python3
"""Bundle the kernel profiling workload for check-debugger.py --check-script."""
import argparse
from pathlib import Path

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, default=root/'build/kernel-profile-check.sh')
args = parser.parse_args()
source = (root/'bootstrap/user/kernel-profile-check.c').read_text()
script = '''set -eu
cd /home
work=$(mktemp -d kernel-profile.XXXXXXXX)
trap 'kgmon -h; rm -rf "$work"' EXIT
cat > "$work/check.c" <<'PROFILE_C_END'
''' + source + '''PROFILE_C_END
cc -O2 -Wall -Wextra -Werror "$work/check.c" -o "$work/check"
kgmon -h -r
"$work/check" empty
"$work/check" run
(cd "$work"; kgmon -h -p
for file in gmon-*.out; do test -s "$file"; done)
kgmon -h -r
"$work/check" empty
echo KERNEL_PROFILE_OK
'''
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(script)
print(args.output)
