#!/usr/bin/env python3
"""Exercise the RAMDISK's actual one-shot interrupt probe with mocked I/O."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
source = (root / 'port/sys/arch/loongarch64/loongarch64/intc.c').read_text()
start = source.index('static void *intc_probe_cookie;')
end = source.index('static void\nintc_diag(', start)
mock = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stddef.h>
typedef unsigned long bus_space_handle_t;
#define IPL_BIO 5
#define IPL_MPSAFE 0x100
static int loongarch64_bs_tag, map_fail, alloc_fail;
static unsigned long loongarch_msi_address = 0x2ff00000;
static unsigned int features, maps, unmaps, allocations, writes, vector_value;
static unsigned long address;
static int (*handler)(void *);
static uint32_t io_read(unsigned long reg) { assert(reg == 8); return features; }
static void io_write(unsigned long reg, uint32_t value) {
 address = reg; vector_value = value; writes++;
}
static int bus_space_map(int *tag, unsigned long addr, unsigned int len,
 int flags, bus_space_handle_t *out) {
 assert(tag == &loongarch64_bs_tag && addr == loongarch_msi_address && len == 4 && flags == 0);
 maps++; *out = addr; return map_fail;
}
static void bus_space_unmap(int *tag, bus_space_handle_t h, unsigned int len) {
 assert(tag == &loongarch64_bs_tag && h == loongarch_msi_address && len == 4);
 unmaps++;
}
static void bus_space_write_4(int *tag, bus_space_handle_t h, unsigned int off, uint32_t val) {
 assert(tag == &loongarch64_bs_tag && off == 0);
 io_write(h, val);
}
static void *loongarch_intc_msi_establish(int level, int (*fn)(void *), void *arg,
 unsigned int *vector) {
 assert(level == (IPL_BIO | IPL_MPSAFE) && arg == NULL);
 allocations++;
 if (alloc_fail) return NULL;
 handler = fn; *vector = 130; return &allocations;
}
'''
tests = r'''
static void reset(void) {
 intc_probe_cookie = NULL; intc_probe_vector = intc_probe_sent = intc_probe_hits = 0;
 intc_probe_virtual = 0; intc_probe_doorbell = 0;
 map_fail = alloc_fail = 0; maps = unmaps = allocations = writes = 0;
 address = vector_value = 0; handler = NULL;
}
int main(void) {
 reset(); features = 8;
 intc_probe_init(); assert(allocations == 1 && maps == 0 && handler != NULL);
 intc_probe_send(); intc_probe_send();
 assert(writes == 1 && address == 0x1140 && vector_value == 130 && intc_probe_hits == 0);
 assert(handler(NULL) == 1 && intc_probe_hits == 1);
 /* QEMU uses the advertised MSI doorbell, not the physical-only send register. */
 reset(); features = 8 | (1 << 11);
 intc_probe_init(); intc_probe_send(); intc_probe_send();
 assert(maps == 1 && writes == 1 && address == loongarch_msi_address && vector_value == 130);
 assert(handler(NULL) == 1 && intc_probe_hits == 1);
 /* No hardware trigger without an available controller, mapping and vector. */
 reset(); features = 0; intc_probe_init(); intc_probe_send();
 assert(maps == 0 && allocations == 0 && writes == 0);
 reset(); features = 8 | (1 << 11); map_fail = 1;
 intc_probe_init(); intc_probe_send();
 assert(maps == 1 && allocations == 0 && writes == 0);
 reset(); features = 8 | (1 << 11); alloc_fail = 1;
 intc_probe_init(); intc_probe_send();
 assert(maps == 1 && allocations == 1 && unmaps == 1 && writes == 0);
 reset(); features = 8; alloc_fail = 1;
 intc_probe_init(); intc_probe_send();
 assert(maps == 0 && allocations == 1 && unmaps == 0 && writes == 0);
 puts("INTC_PROBE_OK: reserved vector, one trigger, separate physical/virtual paths, failure cleanup");
 return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='intc-probe-') as tmp:
    tmp = Path(tmp)
    (tmp / 'test.c').write_text(mock + source[start:end] + tests)
    subprocess.run([os.environ.get('CC', 'cc'), '-O2', '-Wall', '-Wextra', '-Werror',
                    str(tmp / 'test.c'), '-o', str(tmp / 'test')], check=True)
    subprocess.run([str(tmp / 'test')], check=True)
