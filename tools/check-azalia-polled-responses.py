#!/usr/bin/env python3
"""Exercise actual azalia polling code with a response-throttled controller.

This models the observed QEMU CORB stop at RINTCNT, not physical HD Audio.
"""
from pathlib import Path
import re
import resource
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
source = (root/'port/sys/dev/pci/azalia.c').read_text()

def function(name):
    match = re.search(r'\n(?:int|void)\n' + name + r'\(', source)
    assert match, name
    start = source.index('{', match.start())
    end, depth = start + 1, 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[match.start():end]

preamble = r'''
#include <assert.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef unsigned nid_t;
typedef uint32_t corb_entry_t;
typedef struct { uint32_t resp, resp_ex; } rirb_entry_t;
#define UNSOLQ_SIZE 16
#define RIRB_RESP_UNSOL 1
#define HDA_CORBCTL_CORBRUN 2
#define HDA_RIRBCTL_RIRBDMAEN 2
#define HDA_CORBWP_CORBWP 255
#define HDA_RIRBWP_RIRBWP 255
#define HDA_RIRBSTS_RINTFL 1
#define HDA_RIRBSTS_RIRBOIS 4
enum { CORBCTL, CORBWP, RIRBCTL, RIRBWP, RIRBSTS };
typedef struct {
    struct { void *addr; } corb_dma, rirb_dma;
    int corb_entries, rirb_entries, rirb_rp;
    rirb_entry_t unsolq[UNSOLQ_SIZE];
    int unsolq_wp, unsolq_rp;
    int unsol_to, enabled, pending;
    unsigned corbwp, rirbwp, status;
} azalia_t;
static int cold;
static corb_entry_t commands[4];
static rirb_entry_t responses[4];
static void respond(azalia_t *az) {
    if (!az->pending || (az->status & HDA_RIRBSTS_RINTFL)) return;
    az->rirbwp = (az->rirbwp + 1) % az->rirb_entries;
    responses[az->rirbwp] = (rirb_entry_t){0x12340000 + az->corbwp, 0};
    az->status |= HDA_RIRBSTS_RINTFL;
    az->pending = 0;
}
static unsigned readreg(azalia_t *az, int reg) {
    switch (reg) {
    case CORBCTL: case RIRBCTL: return az->enabled ? 2 : 0;
    case CORBWP: return az->corbwp;
    case RIRBWP: return az->rirbwp;
    case RIRBSTS: return az->status;
    default: assert(0); return 0;
    }
}
static void writereg(azalia_t *az, int reg, unsigned value) {
    if (reg == CORBWP) { az->corbwp = value; az->pending = 1; }
    else { assert(reg == RIRBSTS); az->status &= ~value; }
    respond(az);
}
#define AZ_READ_1(a,r) readreg(a,r)
#define AZ_READ_2(a,r) readreg(a,r)
#define AZ_WRITE_1(a,r,v) writereg(a,r,v)
#define AZ_WRITE_2(a,r,v) writereg(a,r,v)
#define DELAY(n) ((void)(n))
#define DPRINTF(x) ((void)0)
#define XNAME(a) "mock-azalia"
static void timeout_add_msec(int *timer, int ms) { assert(ms == 1); ++*timer; }
void azalia_rirb_intr(azalia_t *);
static azalia_t fresh(void) {
    memset(commands, 0, sizeof(commands)); memset(responses, 0, sizeof(responses));
    return (azalia_t){.corb_dma={commands}, .rirb_dma={responses},
        .corb_entries=4, .rirb_entries=4, .enabled=1};
}
'''
body = '\n'.join(function(name) for name in
                 ('azalia_set_command', 'azalia_get_response', 'azalia_rirb_intr'))
tests = r'''
int main(void) {
    azalia_t az;
    uint32_t value;
    for (cold = 0; cold <= 1; cold++) {
        az = fresh();
        for (int i = 0; i < 8; i++) {
            assert(azalia_set_command(&az, 0, 2, 0x200, 0x11) == 0);
            assert(azalia_get_response(&az, &value) == 0);
            assert(value == 0x12340000 + az.corbwp);
        }
        assert(!(az.status & HDA_RIRBSTS_RINTFL));
    }
    cold = 0;
    /* Unsolicited events both before and after the requested response. */
    az = fresh(); az.rirbwp = 3; az.status = HDA_RIRBSTS_RINTFL;
    responses[1] = (rirb_entry_t){11, RIRB_RESP_UNSOL};
    responses[2] = (rirb_entry_t){22, 0};
    responses[3] = (rirb_entry_t){33, RIRB_RESP_UNSOL};
    assert(azalia_get_response(&az, &value) == 0 && value == 22);
    assert(az.rirb_rp == 3 && az.unsolq_wp == 2);
    assert(az.unsolq[0].resp == 11 && az.unsolq[1].resp == 33);
    assert(az.unsol_to == 1 && az.status == 0);
    /* Ring wrap and commands without a response destination. */
    az = fresh(); az.rirb_rp = 3; az.status = HDA_RIRBSTS_RINTFL;
    responses[0] = (rirb_entry_t){44, 0};
    assert(azalia_get_response(&az, NULL) == 0 && az.rirb_rp == 0);
    assert(az.status == 0);
    az = fresh();
    assert(azalia_get_response(&az, &value) == ETIMEDOUT);
    assert(az.unsol_to == 0);
    puts("AZALIA_POLL_OK: consecutive commands, ring wrap, unsolicited events and timeout");
}
'''
with tempfile.TemporaryDirectory(prefix='azalia-poll-') as tmp:
    work = Path(tmp)
    for name, code in [('current', body),
                       ('cold-only', body.replace('\telse\n\t\tazalia_rirb_intr(az);', ''))]:
        (work/'test.c').write_text(preamble + code + tests)
        subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror',
                        str(work/'test.c'), '-o', str(work/name)], check=True)
        result = subprocess.run([str(work/name)], cwd=work, capture_output=True, text=True,
                                preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_CORE, (0, 0)))
        if name == 'current':
            assert result.returncode == 0, result.stderr
            print(result.stdout, end='')
        else:
            assert result.returncode != 0, 'cold-only regression unexpectedly passed'
            assert 'azalia_get_response(&az, &value) == 0' in result.stderr, result.stderr
            print('Cold-only acknowledgement reproduces the response-threshold failure')
