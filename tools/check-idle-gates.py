#!/usr/bin/env python3
"""Check production idle gates with simulated interrupt masking and wait.

This verifies the scheduler decision, not hardware sleep or interrupt delivery.
Use the mapped-entry KVM probe and installed idle measurement for those.
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
source = (root / 'port/sys/arch/loongarch64/loongarch64/idle.c').read_text()
body = source[source.index('void\ncpu_idle_cycle(void)'):source.index('\n#ifdef MULTIPROCESSOR')]
preamble = r'''
#include <assert.h>
#define IPL_NONE 0
#define KASSERT assert
struct cpu_info {
    int ci_cpl, ci_want_resched, ci_ipending;
    struct { unsigned spc_whichqs; } ci_schedstate;
};
static struct cpu_info cpu;
static int enabled, waited, inject;
#define curcpu() (&cpu)
static void intr_disable(void) {
    assert(enabled);
    enabled = 0;
    if (inject) cpu.ci_schedstate.spc_whichqs = 1;
}
static void intr_enable(void) { enabled = 1; }
static void loongarch_idle_wait(void) {
    assert(!enabled);
    waited++;
    enabled = 1;
}
'''
checks = r'''
int main(void) {
    for (int resched = 0; resched < 2; resched++) {
        for (int pending = 0; pending < 2; pending++) {
            for (int queued = 0; queued < 2; queued++) {
                for (inject = 0; inject < 2; inject++) {
                    cpu = (struct cpu_info){0};
                    cpu.ci_want_resched = resched;
                    cpu.ci_ipending = pending;
                    cpu.ci_schedstate.spc_whichqs = queued ? 1U << 31 : 0;
                    waited = 0;
                    enabled = 1;
                    cpu_idle_cycle();
                    if (waited != !(pending || queued || inject)) return 1;
                    assert(enabled);
                    assert(cpu.ci_want_resched == resched);
                    assert(cpu.ci_ipending == pending);
                }
            }
        }
    }
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='idle-gates-') as temp:
    path = Path(temp)
    for name, code in [('current', body), ('old', body.replace(
            'ci->ci_schedstate.spc_whichqs || ci->ci_ipending',
            'ci->ci_schedstate.spc_whichqs || ci->ci_want_resched || ci->ci_ipending'))]:
        (path / 'check.c').write_text(preamble + code + checks)
        subprocess.run(['cc', '-Wall', '-Wextra', '-Werror', str(path / 'check.c'),
                        '-o', str(path / 'check')], check=True)
        result = subprocess.run([str(path / 'check')])
        assert result.returncode == (0 if name == 'current' else 1), name
print('IDLE_GATES_OK: pending work, IRQ race, stale reschedule; old gate rejected')
