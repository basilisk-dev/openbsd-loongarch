#!/usr/bin/env python3
"""Generate original, traced and predicate-based upstream locale handoff checks."""
from pathlib import Path
root = Path(__file__).resolve().parent.parent
s = (root/'upstream/openbsd-8.0/regress/lib/libc/locale/uselocale/uselocale.c').read_text()
trace = '#include <stdio.h>\n' + s
for anchor, event in (
    ('if (flags & SWITCH_SIGNAL) {', 'enter'),
    ('if (flags & SWITCH_WAIT) {', 'after_signal'),
    ('t.tv_sec = time(NULL) + 2;', 'before_wait'),
    ('if ((irc = pthread_mutex_unlock(&mtx)) != 0)', 'after_wait'),
):
    if trace.count(anchor) != 1:
        raise SystemExit('upstream handoff changed; review diagnostic: ' + anchor)
    trace = trace.replace(anchor,
        f'fprintf(stderr, "TRACE step=%d {event}\\n", step);\n\t' + anchor)
a = s.index('static void\nswitch_thread(')
b = s.index('\nstatic void *\nchild_func', a)
# Change only the handoff; keep all original locale assertions.
fixed = s[:a] + '''static int phase;
static void
switch_thread(int step, int flags)
{
    struct timespec t;
    int irc;
    if ((irc = pthread_mutex_lock(&mtx)) != 0)
        errc(1, irc, "lock(%d)", step);
    if (flags & SWITCH_SIGNAL) {
        phase = step;
        if ((irc = pthread_cond_signal(&cond)) != 0)
            errc(1, irc, "signal(%d)", step);
    }
    if (flags & SWITCH_WAIT) {
        t.tv_sec = time(NULL) + 2;
        t.tv_nsec = 0;
        while (phase < (step == 1 ? 2 : 3)) {
            if ((irc = pthread_cond_timedwait(&cond, &mtx, &t)) != 0)
                errc(1, irc, "wait(%d)", step);
        }
    }
    if ((irc = pthread_mutex_unlock(&mtx)) != 0)
        errc(1, irc, "unlock(%d)", step);
}
''' + s[b:]
script = ''
for name, source in [('original', s), ('trace', trace), ('predicate', fixed)]:
    script += f'''cat >/tmp/locale-{name}.c <<'SOURCE_END'
{source}
SOURCE_END
cc -O2 -pthread -Wno-macro-redefined -Wno-int-to-pointer-cast /tmp/locale-{name}.c -o /tmp/locale-{name}
for iteration in 1 2 3; do
    if /tmp/locale-{name}; then
        echo LOCALE_PASS:{name}:$iteration
    else
        echo LOCALE_FAIL:{name}:$iteration
    fi
done
'''
(root/'build/locale-handoff-diagnostic.sh').write_text(script)
print(root/'build/locale-handoff-diagnostic.sh')
