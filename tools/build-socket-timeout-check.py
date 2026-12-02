#!/usr/bin/env python3
"""Instrument release pthread timeout tests without relaxing their assertions."""
from pathlib import Path

root = Path(__file__).resolve().parent.parent
source = root / 'upstream/openbsd-8.0/regress/lib/libpthread'
script = '''work=$(mktemp -d /tmp/socket-timeout.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
'''
files = {'test.h': (source / 'include/test.h').read_text()}
for name in ('1', '2', '3', '3a'):
    text = (source / f'setsockopt/{name}/setsockopt{name}.c').read_text()
    if name != '3':
        anchor = '\ttimespecsub(&t2, &t1, &e);'
        assert text.count(anchor) == 1
        res = 'mono_res_times2' if name == '1' else 'mono_res'
        trace = '''
\tfprintf(stderr, "TIMEOUT_TRACE %s pid=%ld fd=%d requested=%lld.%09ld elapsed=%lld.%09ld tolerance=%lld.%09ld\\n",
\t    __FILE__, (long)getpid(), s, (long long)to->tv_sec, to->tv_nsec,
\t    (long long)e.tv_sec, e.tv_nsec,
\t    (long long)RES.tv_sec, RES.tv_nsec);
'''.replace('RES', res)
        text = text.replace(anchor, anchor + trace)
    files[f'setsockopt{name}.c'] = text
for name, text in files.items():
    script += f"cat > {name} <<'SOURCE_END'\n{text}\nSOURCE_END\n"
script += '''for name in 1 2 3 3a; do
    cc -O2 -pthread -I. setsockopt$name.c -o setsockopt$name
done
for name in 1 2 3; do
    status=0
    ./setsockopt$name || status=$?
    echo SOCKET_TIMEOUT_RESULT:$name:$status
done
echo SOCKET_TIMEOUT_DIAGNOSTIC_DONE
'''
output = root / 'build/socket-timeout-check.sh'
output.write_text(script)
print(output)
