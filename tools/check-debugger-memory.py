#!/usr/bin/env python3
"""Exercise the real debugger walker with synthetic page tables and read faults."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
machine = root / 'port/sys/arch/loongarch64'
harness = r'''
#include <stdint.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <machine/db_memory.h>
#include <machine/pte.h>
#include <machine/vmparam.h>
static uint64_t tables[4][512];
static unsigned reads, fail_at;
static int read_entry(void *arg, uint64_t pa, uint64_t *value) {
    assert(arg == tables);
    reads++;
    if (reads == fail_at) return 0;
    /* Any attempt outside the supplied table RAM is a test failure. */
    assert(pa >= 0x1000 && pa < 0x5000 && (pa & 7) == 0);
    *value = tables[(pa >> 12) - 1][(pa & 4095) / 8];
    return 1;
}
static void map(uint64_t va, uint64_t leaf) {
    memset(tables, 0, sizeof(tables));
    for (unsigned i = 0; i < 3; i++)
        tables[i][LA_PT_INDEX(va, 3-i)] = (i+2) * 4096;
    tables[3][LA_PT_INDEX(va, 0)] = leaf;
    reads = fail_at = 0;
}
static int translate(uint64_t root, uint64_t va, int kernel, uint64_t *pa) {
    reads = 0;
    return db_la_translate(root, va, kernel, read_entry, tables, pa);
}
int main(void) {
    uint64_t pa, va, sentinel = UINT64_C(0xdeadbeef);
    unsigned cases = 0;
    /* Exercise all user-table indices using distinct indices at each level. */
    for (unsigned i = 0; i < 512; i++) {
        va = ((uint64_t)(i & 255) << 39) |
             ((uint64_t)i << 30) | ((uint64_t)(511-i) << 21) |
             ((uint64_t)((i+129)&511) << 12) | (i&1 ? 4095 : 0);
        map(va, UINT64_C(0x12345678000) | LA_PTE_PRESENT);
        assert(translate(0x1000, va, 0, &pa));
        assert(pa == (UINT64_C(0x12345678000) | (va & 4095)));
        assert(reads == 4);
        cases++;
    }
    const uint64_t addresses[] = {0, 4095, VM_MAXUSER_ADDRESS-1,
        VM_MIN_KERNEL_ADDRESS, VM_MIN_KERNEL_ADDRESS+4095,
        VM_MAX_KERNEL_ADDRESS-1};
    for (unsigned i = 0; i < sizeof(addresses)/sizeof(addresses[0]); i++) {
        va = addresses[i];
        int kernel = i >= 3;
        map(va, LA_PTE_PRESENT | LA_PTE_V | LA_PTE_NX | LA_PTE_NR);
        assert(translate(0x1000, va, kernel, &pa));
        assert(pa == (va & 4095)); /* physical page zero is valid */
        for (unsigned j = 1; j <= 4; j++) {
            fail_at = j; pa = sentinel;
            assert(!translate(0x1000, va, kernel, &pa));
            assert(pa == sentinel && reads == j);
        }
        fail_at = 0;
        const uint64_t malformed[] = {0, 1, 0x1001, UINT64_C(1)<<48};
        for (unsigned j = 0; j < sizeof(malformed)/sizeof(malformed[0]); j++) {
            pa = sentinel;
            assert(!translate(malformed[j], va, kernel, &pa));
            assert(pa == sentinel && reads == 0);
            for (unsigned k = 0; k < 3; k++) {
                map(va, LA_PTE_PRESENT);
                tables[k][LA_PT_INDEX(va, 3-k)] = malformed[j];
                assert(!translate(0x1000, va, kernel, &pa));
                assert(pa == sentinel && reads == k+1);
            }
        }
        map(va, 0x8000 | LA_PTE_V); pa = sentinel;
        assert(!translate(0x1000, va, kernel, &pa));
        assert(pa == sentinel && reads == 4);
        cases++;
    }
    const uint64_t invalid[] = {VM_MAXUSER_ADDRESS, VM_MIN_KERNEL_ADDRESS-1,
        VM_MAX_KERNEL_ADDRESS, UINT64_MAX, IO_DMAP_BASE, DMAP_MAX_ADDRESS};
    for (unsigned i = 0; i < sizeof(invalid)/sizeof(invalid[0]); i++) {
        for (int kernel = 0; kernel <= 1; kernel++) {
            pa = sentinel;
            assert(!translate(0x1000, invalid[i], kernel, &pa));
            assert(pa == sentinel && reads == 0);
        }
        cases++;
    }
    const uint64_t direct[] = {DMAP_MIN_ADDRESS, DMAP_MIN_ADDRESS+4095,
        DMAP_MAX_ADDRESS-1};
    for (unsigned i = 0; i < sizeof(direct)/sizeof(direct[0]); i++) {
        assert(translate(0, direct[i], 1, &pa));
        assert(pa == direct[i]-DMAP_MIN_ADDRESS && reads == 0);
        pa = sentinel;
        assert(!translate(0, direct[i], 0, &pa));
        assert(pa == sentinel && reads == 0);
        cases++;
    }
    printf("PASS: %u debugger translation fixtures and injected failures\n", cases);
}
'''
with tempfile.TemporaryDirectory(prefix='loong-ddb-memory-') as directory:
    tmp = Path(directory)
    (tmp / 'machine').symlink_to(machine / 'include', target_is_directory=True)
    source = tmp / 'check.c'
    source.write_text(harness)
    binary = tmp / 'check'
    subprocess.run([os.environ.get('CC', 'cc'), '-std=c99', '-O2', '-Wall',
                    '-Wextra', '-Werror', '-include', 'stdint.h', '-I', str(tmp),
                    str(source), str(machine / 'loongarch64/db_translate.c'),
                    '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
