#!/usr/bin/env python3
"""Exercise the actual LoongArch CardBus adapter with mock PCI resources.

Checks resource bounds and inverse bus mapping, not physical CardBus hardware.
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
source = root / 'port/sys/arch/loongarch64/loongarch64/rbus_machdep.c'
body = '\n'.join(line for line in source.read_text().splitlines()
                 if not line.startswith('#include'))
preamble = r'''
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#define KASSERT assert
#define MIN(a,b) ((a)<(b)?(a):(b))
typedef uint64_t bus_addr_t;
typedef uint64_t bus_size_t;
typedef uint64_t bus_space_handle_t;
struct bus_space;
typedef struct bus_space *bus_space_tag_t;
struct bus_space { bus_addr_t bus_base; int (*_space_map)(void); };
struct extent { bus_addr_t ex_start, ex_end; };
struct device { int unused; };
struct pci_attach_args {
    bus_space_tag_t pa_memt, pa_iot;
    struct extent *pa_memex, *pa_ioex;
};
struct rbustag {
    bus_space_tag_t bt;
    struct extent *ex;
    bus_addr_t start, end;
};
typedef struct rbustag *rbus_tag_t;
static struct rbustag result;
static int unmaps;
static int generic_space_map(void) { return 0; }
static void bus_space_unmap(bus_space_tag_t t, bus_space_handle_t h,
    bus_size_t size) { (void)t; (void)h; assert(size == 4096); unmaps++; }
static rbus_tag_t rbus_new_root_share(bus_space_tag_t bt, struct extent *ex,
    bus_addr_t start, bus_size_t size) {
    assert(start >= ex->ex_start && start + size <= ex->ex_end);
    result = (struct rbustag){bt, ex, start, start + size};
    return &result;
}
'''
# Use the architecture's real direct-window constants.
vmparam = root / 'port/sys/arch/loongarch64/include/vmparam.h'
constants = '\n'.join(line for line in vmparam.read_text().splitlines()
                      if line.startswith(('#define DMAP_MIN_ADDRESS ',
                                          '#define DMAP_MAX_ADDRESS ',
                                          '#define IO_DMAP_BASE ')))
tests = r'''
int main(void) {
    struct bus_space mem = {0, generic_space_map};
    struct bus_space io = {0x18000000, generic_space_map};
    struct extent mex = {0, 0xffffffffffff}, iex = {0x1000, 0xffff};
    struct pci_attach_args pa = {&mem, &io, &mex, &iex};
    rbus_tag_t rb;
    bus_addr_t addr;
    rb = rbus_pccbb_parent_mem(NULL, &pa);
    assert(rb->ex == &mex && rb->bt == &mem);
    assert(rb->start == 0 && rb->end == 0xffffffff);
    rb = rbus_pccbb_parent_io(NULL, &pa);
    assert(rb->ex == &iex && rb->bt == &io);
    assert(rb->start == 0x1000 && rb->end == 0xffff);
    mex.ex_start = 0x20000000; mex.ex_end = 0x2fffffff;
    rb = rbus_pccbb_parent_mem(NULL, &pa);
    assert(rb->start == mex.ex_start && rb->end == mex.ex_end);
    mex.ex_start = 0x100000000; mex.ex_end = 0x1ffffffff;
    assert(rbus_pccbb_parent_mem(NULL, &pa) == &rbus_null);
    pa.pa_ioex = NULL;
    assert(rbus_pccbb_parent_io(NULL, &pa) == &rbus_null);
    for (int i = 0; i < 2; i++) {
        bus_addr_t window = i ? DMAP_MIN_ADDRESS : IO_DMAP_BASE;
        loongarch_rbus_unmap(&mem, window | 0x20001000, 4096, &addr);
        assert(addr == 0x20001000);
        loongarch_rbus_unmap(&io, window | (io.bus_base + 0x2000),
            4096, &addr);
        assert(addr == 0x2000);
    }
    assert(unmaps == 4);
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='loong-rbus-') as temp:
    path = Path(temp)
    (path / 'test.c').write_text(preamble + constants + '\n' + body + tests)
    subprocess.run(['cc', '-std=c99', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-parameter', str(path / 'test.c'),
                    '-o', str(path / 'test')], check=True)
    subprocess.run([str(path / 'test')], check=True)
print('CardBus resource bounds and direct-window unmapping passed')
