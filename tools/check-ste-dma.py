#!/usr/bin/env python3
"""Check ste descriptor DMA allocation failure cleanup and 32-bit addressing.

Compiles the actual driver allocator and structures with a fault-injecting DMA
backend. Packet DMA and physical NIC operation are not covered by this test.
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
source = (root/'port/sys/dev/pci/if_ste.c').read_text()
start = source.index('static int\nste_alloc_list(')
helpers = source[start:source.index('\nstatic void\nste_free_list(', start)]
prelude = r'''
#include <assert.h>
#include <sys/types.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#define KASSERT assert
#define PAGE_SIZE 4096
#define BUS_DMA_NOWAIT 1
#define BUS_DMA_COHERENT 2
#define bzero(p,n) memset(p,0,n)
typedef uint64_t bus_addr_t;
typedef uint64_t bus_size_t;
typedef void *bus_dma_tag_t;
typedef uintptr_t bus_space_tag_t;
typedef uintptr_t bus_space_handle_t;
typedef struct { bus_addr_t ds_addr; bus_size_t ds_len; } bus_dma_segment_t;
struct dma_map { int dm_nsegs; bus_dma_segment_t dm_segs[2]; };
typedef struct dma_map *bus_dmamap_t;
struct device { int unused; };
struct arpcom { int unused; };
struct timeout { int unused; };
typedef int mii_data_t;
#include "if_stereg.h"
static int step, fail_step, allocated, mapped, created, loaded;
static int segments = 1;
static bus_addr_t address = 0x12345000;
static void *memory;
static struct dma_map dmamap;
static int fail(void) { return ++step == fail_step; }
static int bus_dmamem_alloc(bus_dma_tag_t tag, bus_size_t size,
    bus_size_t align, bus_size_t boundary, bus_dma_segment_t *seg,
    int maxsegs, int *nsegs, int flags) {
    assert(!allocated && align == PAGE_SIZE && maxsegs == 1);
    if (fail()) return ENOMEM;
    allocated = 1; *nsegs = 1; seg->ds_addr = address; seg->ds_len = size;
    return 0;
}
static int bus_dmamem_map(bus_dma_tag_t tag, bus_dma_segment_t *seg,
    int nsegs, bus_size_t size, caddr_t *va, int flags) {
    assert(allocated && !mapped && nsegs == 1);
    assert(flags & BUS_DMA_COHERENT);
    if (fail()) return ENOMEM;
    memory = malloc(size); assert(memory); memset(memory,0xa5,size);
    *va = memory; mapped = 1; return 0;
}
static int bus_dmamap_create(bus_dma_tag_t tag, bus_size_t size,
    int nsegs, bus_size_t maxsegsize, bus_size_t boundary,
    int flags, bus_dmamap_t *map) {
    assert(mapped && !created && nsegs == 1 && maxsegsize == size);
    if (fail()) return ENOMEM;
    *map = &dmamap; created = 1; return 0;
}
static int bus_dmamap_load(bus_dma_tag_t tag, bus_dmamap_t map,
    void *va, bus_size_t size, void *proc, int flags) {
    assert(created && !loaded && va == memory);
    if (fail()) return ENOMEM;
    map->dm_nsegs = segments;
    map->dm_segs[0] = (bus_dma_segment_t){address, size};
    loaded = 1; return 0;
}
static void bus_dmamap_unload(bus_dma_tag_t tag, bus_dmamap_t map) {
    assert(loaded && created); loaded = 0;
}
static void bus_dmamap_destroy(bus_dma_tag_t tag, bus_dmamap_t map) {
    assert(created && !loaded); created = 0;
}
static void bus_dmamem_unmap(bus_dma_tag_t tag, caddr_t va, bus_size_t size) {
    assert(mapped && !created && va == memory);
    free(memory); memory = NULL; mapped = 0;
}
static void bus_dmamem_free(bus_dma_tag_t tag, bus_dma_segment_t *seg, int nsegs) {
    assert(allocated && !mapped); allocated = 0;
}
'''
tests = r'''
static void clean(struct ste_softc *sc) {
    bus_dmamap_unload(sc->ste_dmat, sc->ste_list_map);
    bus_dmamap_destroy(sc->ste_dmat, sc->ste_list_map);
    bus_dmamem_unmap(sc->ste_dmat, (caddr_t)sc->ste_ldata,
        sizeof(*sc->ste_ldata));
    bus_dmamem_free(sc->ste_dmat, &sc->ste_list_seg, sc->ste_list_nsegs);
}
int main(void) {
    struct ste_softc sc;
    for (fail_step = 1; fail_step <= 4; fail_step++) {
        memset(&sc, 0, sizeof(sc)); step = 0;
        assert(ste_alloc_list(&sc) == ENOMEM);
        assert(!allocated && !mapped && !created && !loaded);
        assert(sc.ste_ldata == NULL && sc.ste_list_map == NULL);
    }
    fail_step = 0;
    for (int test = 0; test < 4; test++) {
        memset(&sc, 0, sizeof(sc)); step = 0;
        address = test == 0 ? 0x100000000ULL :
            test == 1 ? 0xffffffffULL - sizeof(struct ste_list_data) + 2 :
            0x12345000;
        segments = test == 2 ? 2 : 1;
        if (test < 3) {
            assert(ste_alloc_list(&sc) == EFBIG);
            assert(!allocated && !mapped && !created && !loaded);
        } else {
            assert(ste_alloc_list(&sc) == 0);
            assert(ste_list_addr(&sc, &sc.ste_ldata->ste_rx_list[0]) == address);
            const void *last = &sc.ste_ldata->ste_tx_list[STE_TX_LIST_CNT - 1];
            assert(ste_list_addr(&sc, last) == address +
                ((const char *)last - (const char *)sc.ste_ldata));
            for (size_t i = 0; i < sizeof(*sc.ste_ldata); i++)
                assert(((unsigned char *)sc.ste_ldata)[i] == 0);
            clean(&sc);
        }
    }
    /* A ring whose final byte is exactly UINT32_MAX remains addressable. */
    memset(&sc, 0, sizeof(sc));
    address = 0xffffffffULL - sizeof(struct ste_list_data) + 1;
    assert(ste_alloc_list(&sc) == 0); clean(&sc);
    assert(!allocated && !mapped && !created && !loaded);
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='loong-ste-dma-') as temp:
    path = Path(temp)
    (path/'test.c').write_text(prelude + helpers + tests)
    subprocess.run(['cc', '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-parameter', '-I', str(root/'port/sys/dev/pci'),
                    str(path/'test.c'), '-o', str(path/'test')], check=True)
    subprocess.run([str(path/'test')], check=True)
print('ste DMA ring: allocation failures, cleanup, zeroing and address bounds passed')
