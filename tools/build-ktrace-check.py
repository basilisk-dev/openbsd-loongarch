#!/usr/bin/env python3
"""Generate syscall/signal/I/O trace checks and the upstream mkstemp regression."""
from pathlib import Path

root = Path(__file__).resolve().parent.parent
script = '''work=$(mktemp -d /tmp/ktrace-check.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
'''
files = {
    'ktrace-check.c': root/'bootstrap/user/ktrace-check.c',
    'Makefile': root/'upstream/openbsd-8.0/regress/lib/libc/mkstemp/Makefile',
    'mkstemp_test.c': root/'upstream/openbsd-8.0/regress/lib/libc/mkstemp/mkstemp_test.c',
}
for name, source in files.items():
    script += f"cat > {name} <<'SOURCE_END'\n{source.read_text()}\nSOURCE_END\n"
script += '''cc -O2 ktrace-check.c -o ktrace-check
ktrace -i -f trace.out ./ktrace-check
kdump -f trace.out > trace.txt
grep 'CALL.*open(' trace.txt
grep 'RET .*open.*errno 2' trace.txt
grep 'CALL.*write(' trace.txt
grep 'CALL.*read(' trace.txt
grep 'CALL.*execve(' trace.txt
grep 'GIO.*wrote 12 bytes' trace.txt
grep 'PSIG.*SIGUSR1' trace.txt
grep 'KTRACE_CHILD_OK' trace.txt
echo KTRACE_SYSCALL_SIGNAL_IO_OK
make REGRESS_LOG="$work/regress.log" REGRESS_FAIL_EARLY=yes all
cat "$work/regress.log"
grep '^SUCCESS ' "$work/regress.log"
test -s output/ktrace.out
kdump -f output/ktrace.out > mkstemp-trace.txt
grep -q 'CALL.*open(' mkstemp-trace.txt
echo KTRACE_MKSTEMP_OK
'''
output = root/'build/ktrace-check.sh'
output.write_text(script)
print(output)
