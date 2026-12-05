#!/usr/bin/env python3
"""Bundle assembly return-check ABI and runtime tests for a disposable guest."""
import argparse
from pathlib import Path

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, default=root/'build/asm-return-check.sh')
args = parser.parse_args()
script = '''set -eu
ulimit -c 0
work=$(mktemp -d /home/asm-return.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
'''
for name, source, marker in (
    ('asm.h', 'port/sys/arch/loongarch64/include/asm.h', 'ASM_HEADER_END'),
    ('check.S', 'bootstrap/user/asm-return-check.S', 'ASM_CODE_END'),
    ('check.c', 'bootstrap/user/asm-return-check.c', 'ASM_C_END'),
):
    script += f'cat > "$work/{name}" <<\'{marker}\'\n'
    script += (root/source).read_text() + '\n' + marker + '\n'
script += '''for mode in pie static-pie static; do
    case $mode in
    pie) flags= ;;
    static-pie) flags="-static -pie" ;;
    static) flags="-static -nopie" ;;
    esac
    cc -O2 -Wall -Wextra -Werror -D_RET_PROTECTOR -I"$work" $flags \
        "$work/check.c" "$work/check.S" -o "$work/check-$mode"
    "$work/check-$mode"
    echo "ASM_RETURN_MODE_OK: $mode"
done
echo ASM_RETURN_ALL_OK
'''
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(script)
print(args.output)
