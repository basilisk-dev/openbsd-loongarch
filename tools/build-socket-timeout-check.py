#!/usr/bin/env python3
"""Generate original timeout diagnostics or a separate socket-semantics check."""
from pathlib import Path
import argparse

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--scheduler-tolerance', action='store_true',
    help='separate semantic check: verify SO_RCVTIMEO and allow two clock ticks of timing error')
args = parser.parse_args()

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
        if args.scheduler_tolerance:
            text = text.replace('#include <sys/types.h>',
                '#include <sys/types.h>\n#include <sys/sysctl.h>')
            setup = '''
    struct clockinfo clock;
    size_t clock_size = sizeof(clock);
    int mib[] = { CTL_KERN, KERN_CLOCKRATE };
    struct timeval configured;
    socklen_t configured_size = sizeof(configured);
    CHECKe(sysctl(mib, 2, &clock, &clock_size, NULL, 0));
    ASSERT(clock.hz > 0);
    RES.tv_sec = 0;
    RES.tv_nsec = 2000000000L / clock.hz;
    CHECKe(getsockopt(s, SOL_SOCKET, SO_RCVTIMEO, &configured,
        &configured_size));
    ASSERT(configured_size == sizeof(configured));
    ASSERT(configured.tv_sec == to->tv_sec);
    ASSERT(configured.tv_usec * 1000 == to->tv_nsec);
'''.replace('RES', res)
            check_anchor = '\tASSERT(signal(SIGALRM, alarm_handler) != SIG_ERR);'
            assert text.count(check_anchor) == 1
            text = text.replace(check_anchor, setup + check_anchor)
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
if args.scheduler_tolerance:
    script = script.replace('echo SOCKET_TIMEOUT_RESULT:$name:$status',
        'echo SOCKET_SEMANTICS_RESULT:$name:$status\n    test "$status" -eq 0')
    script = script.replace('SOCKET_TIMEOUT_DIAGNOSTIC_DONE', 'SOCKET_SEMANTICS_OK')
    output = root / 'build/socket-semantics-check.sh'
output.write_text(script)
print(output)
