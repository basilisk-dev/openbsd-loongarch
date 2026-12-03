#!/usr/bin/env python3
"""Fault-inject ste packet-map allocation, RX replacement and TX encapsulation.

Uses actual driver helpers and structures. Does not emulate a physical NIC.
"""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
source = (root/'port/sys/dev/pci/if_ste.c').read_text()
def section(start, end):
    pos = source.index(start)
    return source[pos:source.index(end, pos)]
helpers = section('static int\nste_alloc_packet_maps(', '\nstatic void\nste_desc_sync(')
helpers += section('int\nste_newbuf(', '\nint\nste_init_rx_list(')
helpers += section('int\nste_encap(', '\nvoid\nste_start(')
helpers += section('static void\nste_desc_sync(', '\nstatic u_int32_t\nste_rx_status(')
helpers += section('void\nste_rxeof(', '\nvoid\nste_txeoc(')
helpers += section('void\nste_txeof(', '\nvoid\nste_stats_update(')
preamble = r'''
#include <assert.h>
#include <sys/types.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#define KASSERT assert
#define MCLBYTES 2048
#define ETHER_ALIGN 2
#define ETHER_MAX_DIX_LEN 1518
#define ETHER_VLAN_ENCAP_LEN 4
#define M_DONTWAIT 0
#define MT_DATA 1
#define M_EXT 1
#define BUS_DMA_NOWAIT 1
#define BUS_DMASYNC_POSTREAD 1
#define BUS_DMASYNC_PREREAD 2
#define BUS_DMASYNC_PREWRITE 4
#define BUS_DMASYNC_POSTWRITE 8
typedef uint64_t bus_addr_t;
typedef uint64_t bus_size_t;
typedef void *bus_dma_tag_t;
typedef uintptr_t bus_space_tag_t;
typedef uintptr_t bus_space_handle_t;
typedef struct { bus_addr_t ds_addr; bus_size_t ds_len; } bus_dma_segment_t;
struct mbuf { int m_flags, m_len; struct { int len; } m_pkthdr; };
struct dma_map {
    int dm_nsegs, loaded, maxsegs, sync, id;
    bus_size_t dm_mapsize;
    bus_dma_segment_t dm_segs[9];
    struct mbuf *mbuf;
};
typedef struct dma_map *bus_dmamap_t;
struct device { int unused; };
struct ifqueue { int active; };
struct ifnet { int if_ierrors, if_timer; struct ifqueue if_snd; };
struct arpcom { struct ifnet ac_if; };
struct mbuf_list { struct mbuf *packets[64]; int count; };
#define MBUF_LIST_INITIALIZER() { {NULL}, 0 }
static void ifq_clr_oactive(struct ifqueue *q) { q->active = 0; }
static void ml_enqueue(struct mbuf_list *list, struct mbuf *m) {
    list->packets[list->count++] = m;
}
static int received;
static void if_input(struct ifnet *, struct mbuf_list *);
struct timeout { int unused; };
typedef int mii_data_t;
#include "if_stereg.h"
static bus_dmamap_t maps[STE_RX_LIST_CNT + STE_TX_LIST_CNT + 1];
static int map_count, create_calls, create_fail;
static int mbuf_count, mbuf_fail, cluster_fail, load_error, defrag_error;
static int fragments = 1, high_address, load_calls, defrag_calls;
static int postreads, prereads, prewrites, unloads;
static struct dma_map ring_map;
static int desc_syncs;
static int bus_dmamap_create(bus_dma_tag_t tag, bus_size_t size, int nsegs,
    bus_size_t maxsize, bus_size_t boundary, int flags, bus_dmamap_t *map) {
    if (++create_calls == create_fail) return ENOMEM;
    assert(size == MCLBYTES && maxsize == MCLBYTES && boundary == 0);
    int slot;
    for (slot = 0; maps[slot]; slot++);
    *map = calloc(1, sizeof(**map)); assert(*map);
    (*map)->id = slot; (*map)->maxsegs = nsegs;
    maps[slot] = *map; map_count++; return 0;
}
static void bus_dmamap_destroy(bus_dma_tag_t tag, bus_dmamap_t map) {
    assert(!map->loaded && maps[map->id] == map);
    maps[map->id] = NULL; free(map); map_count--;
}
static struct mbuf *new_mbuf(void) {
    if (mbuf_fail) return NULL;
    struct mbuf *m = calloc(1,sizeof(*m)); assert(m); mbuf_count++; return m;
}
#define MGETHDR(m,f,t) ((m) = new_mbuf())
#define MCLGET(m,f) do { if (!cluster_fail) (m)->m_flags |= M_EXT; } while (0)
static void m_freem(struct mbuf *m) {
    for (size_t i = 0; i < sizeof(maps)/sizeof(maps[0]); i++)
        assert(!maps[i] || !maps[i]->loaded || maps[i]->mbuf != m);
    free(m); mbuf_count--;
}
static void if_input(struct ifnet *ifp, struct mbuf_list *list) {
    for (int i = 0; i < list->count; i++) {
        assert(list->packets[i]->m_len == 100);
        received++; m_freem(list->packets[i]);
    }
}
static void m_adj(struct mbuf *m, int len) {
    m->m_len -= len; m->m_pkthdr.len -= len;
}
static int m_defrag(struct mbuf *m, int flags) {
    defrag_calls++;
    if (defrag_error) return defrag_error;
    load_error = 0; fragments = 1; return 0;
}
static int bus_dmamap_load_mbuf(bus_dma_tag_t tag, bus_dmamap_t map,
    struct mbuf *m, int flags) {
    assert(!map->loaded); load_calls++;
    if (load_error) return load_error;
    assert(fragments >= 0 && fragments <= 9);
    map->loaded = 1; map->dm_nsegs = fragments; map->mbuf = m;
    map->dm_mapsize = m->m_pkthdr.len; map->sync = 0;
    for (int i = 0; i < fragments; i++) {
        map->dm_segs[i].ds_addr = high_address ? 0x100000000ULL : 0x1000ULL + 4096ULL*i;
        map->dm_segs[i].ds_len = m->m_pkthdr.len / fragments;
    }
    return 0;
}
static void bus_dmamap_sync(bus_dma_tag_t tag, bus_dmamap_t map,
    bus_size_t offset, bus_size_t size, int ops) {
    if (map == &ring_map) {
        assert(offset + size <= map->dm_mapsize);
        assert(ops == (BUS_DMASYNC_PREREAD | BUS_DMASYNC_PREWRITE) ||
            ops == (BUS_DMASYNC_POSTREAD | BUS_DMASYNC_POSTWRITE));
        desc_syncs++; return;
    }
    assert(map->loaded && offset == 0 && size == map->dm_mapsize);
    if (ops == BUS_DMASYNC_POSTREAD) {
        assert(map->sync == BUS_DMASYNC_PREREAD); postreads++;
    } else if (ops == BUS_DMASYNC_PREREAD) prereads++;
    else if (ops == BUS_DMASYNC_PREWRITE) prewrites++;
    else assert(ops == BUS_DMASYNC_POSTWRITE && map->sync == BUS_DMASYNC_PREWRITE);
    map->sync = ops;
}
static void bus_dmamap_unload(bus_dma_tag_t tag, bus_dmamap_t map) {
    assert(map->loaded);
    map->loaded = 0; map->dm_nsegs = 0; map->mbuf = NULL; unloads++;
}
'''
tests = r'''
int main(void) {
    struct ste_softc sc;
    struct ste_list_data ring = {0};
    int total = STE_RX_LIST_CNT + STE_TX_LIST_CNT + 1;
    struct dma_map boundary = { .dm_nsegs = 1 };
    boundary.dm_segs[0] = (bus_dma_segment_t){0xffffffffULL, 1};
    assert(ste_map_addressable(&boundary));
    boundary.dm_segs[0].ds_len = 2;
    assert(!ste_map_addressable(&boundary));
    boundary.dm_segs[0] = (bus_dma_segment_t){0x1000, STE_FRAG_LEN + 1};
    assert(!ste_map_addressable(&boundary));
    boundary.dm_segs[0].ds_len = 0;
    assert(!ste_map_addressable(&boundary));
    /* Every possible partially-created packet map set must unwind fully. */
    for (create_fail = 1; create_fail <= total; create_fail++) {
        memset(&sc,0,sizeof(sc)); create_calls = 0;
        assert(ste_alloc_packet_maps(&sc) == ENOMEM);
        assert(map_count == 0);
        for (int i=0; i<STE_RX_LIST_CNT; i++) assert(!sc.ste_cdata.ste_rx_chain[i].ste_map);
        for (int i=0; i<STE_TX_LIST_CNT; i++) assert(!sc.ste_cdata.ste_tx_chain[i].ste_map);
        assert(!sc.ste_rx_sparemap);
    }
    create_fail = 0; memset(&sc,0,sizeof(sc));
    assert(ste_alloc_packet_maps(&sc) == 0 && map_count == total);
    struct ste_chain_onefrag *rx = &sc.ste_cdata.ste_rx_chain[0];
    struct ste_chain *tx = &sc.ste_cdata.ste_tx_chain[0];
    rx->ste_ptr = &ring.ste_rx_list[0]; tx->ste_ptr = &ring.ste_tx_list[0];
    assert(ste_newbuf(&sc, rx) == 0);
    assert(rx->ste_mbuf && rx->ste_map->loaded && !sc.ste_rx_sparemap->loaded);
    assert(rx->ste_ptr->ste_frag.ste_addr == rx->ste_map->dm_segs[0].ds_addr);
    assert(rx->ste_map->dm_mapsize == MCLBYTES - ETHER_ALIGN);
    struct mbuf *old = rx->ste_mbuf;
    bus_dmamap_t oldmap = rx->ste_map, spare = sc.ste_rx_sparemap;
    for (int failure=0; failure<5; failure++) {
        mbuf_fail = failure == 0; cluster_fail = failure == 1;
        load_error = failure == 2 ? ENOMEM : 0;
        fragments = failure == 3 ? 2 : 1; high_address = failure == 4;
        assert(ste_newbuf(&sc, rx) == ENOBUFS);
        assert(rx->ste_mbuf == old && rx->ste_map == oldmap);
        assert(sc.ste_rx_sparemap == spare && !spare->loaded && oldmap->loaded);
        assert(mbuf_count == 1 && postreads == 0 && prereads == 1);
    }
    mbuf_fail = cluster_fail = load_error = high_address = 0; fragments = 1;
    assert(ste_newbuf(&sc, rx) == 0);
    assert(rx->ste_map == spare && sc.ste_rx_sparemap == oldmap);
    assert(!oldmap->loaded && spare->loaded && postreads == 1 && prereads == 2);
    m_freem(old); assert(mbuf_count == 1);
    /* TX errors free the packet, without leaving a loaded map or owned mbuf. */
    for (int failure=0; failure<5; failure++) {
        struct mbuf *m = new_mbuf(); m->m_len = m->m_pkthdr.len = 1520;
        load_error = failure == 0 ? ENOMEM : failure == 1 ? EFBIG : 0;
        defrag_error = failure == 1 ? ENOMEM : 0;
        fragments = failure == 2 ? 0 : failure == 3 ? 9 : 1;
        high_address = failure == 4;
        assert(ste_encap(&sc,tx,m) != 0);
        assert(!tx->ste_mbuf && !tx->ste_map->loaded && mbuf_count == 1);
    }
    load_error = defrag_error = high_address = 0;
    for (int test=0; test<2; test++) {
        struct mbuf *m = new_mbuf(); m->m_len = m->m_pkthdr.len = 1520;
        fragments = test == 0 ? STE_MAXFRAGS : 1;
        load_error = test == 1 ? EFBIG : 0;
        assert(ste_encap(&sc,tx,m) == 0);
        assert(tx->ste_mbuf == m && tx->ste_map->loaded);
        int n = tx->ste_map->dm_nsegs;
        for (int i=0;i<n;i++) {
            assert(tx->ste_ptr->ste_frags[i].ste_addr == tx->ste_map->dm_segs[i].ds_addr);
            assert((tx->ste_ptr->ste_frags[i].ste_len & STE_FRAG_LEN) == tx->ste_map->dm_segs[i].ds_len);
            assert(!!(tx->ste_ptr->ste_frags[i].ste_len & STE_FRAG_LAST) == (i == n-1));
        }
        bus_dmamap_sync(sc.ste_dmat,tx->ste_map,0,tx->ste_map->dm_mapsize,BUS_DMASYNC_POSTWRITE);
        bus_dmamap_unload(sc.ste_dmat,tx->ste_map); m_freem(m); tx->ste_mbuf = NULL;
    }
    assert(prewrites == 2 && defrag_calls == 2);
    sc.ste_ldata = &ring; sc.ste_list_map = &ring_map;
    ring_map.dm_mapsize = sizeof(ring);
    for (int i=0; i<STE_RX_LIST_CNT; i++) {
        sc.ste_cdata.ste_rx_chain[i].ste_ptr = &ring.ste_rx_list[i];
        sc.ste_cdata.ste_rx_chain[i].ste_next =
            &sc.ste_cdata.ste_rx_chain[(i+1)%STE_RX_LIST_CNT];
    }
    /* Actual RX completion re-arms old mappings on error or allocation failure. */
    for (int failure=0; failure<3; failure++) {
        old = rx->ste_mbuf; oldmap = rx->ste_map;
        sc.ste_cdata.ste_rx_head = rx;
        rx->ste_ptr->ste_status = STE_RXSTAT_DMADONE | 100 |
            (failure == 0 ? STE_RXSTAT_FRAME_ERR : 0);
        mbuf_fail = failure == 1;
        ste_rxeof(&sc);
        assert(rx->ste_ptr->ste_status == 0);
        assert(rx->ste_map->loaded && rx->ste_map->sync == BUS_DMASYNC_PREREAD);
        if (failure < 2) {
            assert(rx->ste_mbuf == old && rx->ste_map == oldmap && received == 0);
        } else assert(received == 1 && rx->ste_mbuf != old);
        assert(mbuf_count == 1);
    }
    assert(sc.arpcom.ac_if.if_ierrors == 2);
    /* Actual TX completion must leave unfinished packets mapped, then release. */
    struct mbuf *m = new_mbuf(); m->m_len = m->m_pkthdr.len = 1520;
    assert(ste_encap(&sc,tx,m) == 0);
    sc.ste_cdata.ste_tx_cons = 0; sc.ste_cdata.ste_tx_prod = 1;
    sc.arpcom.ac_if.if_timer = 5; sc.arpcom.ac_if.if_snd.active = 1;
    ste_txeof(&sc);
    assert(tx->ste_mbuf == m && tx->ste_map->loaded);
    assert(sc.ste_cdata.ste_tx_cons == 0 && mbuf_count == 2);
    tx->ste_ptr->ste_ctl |= STE_TXCTL_DMADONE;
    ste_txeof(&sc);
    assert(!tx->ste_mbuf && !tx->ste_map->loaded);
    assert(sc.ste_cdata.ste_tx_cons == 1 && mbuf_count == 1);
    assert(sc.arpcom.ac_if.if_timer == 0 && !sc.arpcom.ac_if.if_snd.active);
    assert(desc_syncs > 0);
    bus_dmamap_sync(sc.ste_dmat,rx->ste_map,0,rx->ste_map->dm_mapsize,BUS_DMASYNC_POSTREAD);
    bus_dmamap_unload(sc.ste_dmat,rx->ste_map); m_freem(rx->ste_mbuf);
    for (int i=0;i<total;i++) bus_dmamap_destroy(NULL,maps[i]);
    assert(map_count == 0 && mbuf_count == 0);
    return 0;
}
'''
# Avoid a GCC logical-not-parentheses warning in the assertion itself.
tests = tests.replace('assert(!!(tx->ste_ptr->ste_frags[i].ste_len & STE_FRAG_LAST) ==',
                      'assert((!!(tx->ste_ptr->ste_frags[i].ste_len & STE_FRAG_LAST)) ==')
with tempfile.TemporaryDirectory(prefix='loong-ste-packet-') as temp:
    path = Path(temp)
    (path/'test.c').write_text(preamble + helpers + tests)
    subprocess.run(['cc', '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-parameter', '-I', str(root/'port/sys/dev/pci'),
                    str(path/'test.c'), '-o', str(path/'test')], check=True)
    subprocess.run([str(path/'test')], check=True)
print('ste packet DMA: map allocation failures, RX replacement/completion and TX error/segment/completion cases passed')
