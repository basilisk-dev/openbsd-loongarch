/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/bus.h>

/* Synchronization fixture only: no allocator or device DMA is simulated. */
u_long bus_dma_bounces;
static struct {
    struct machine_bus_dmamap map;
    bus_dma_segment_t extra[1];
} fixture;
CTASSERT(offsetof(__typeof__(fixture), extra) ==
    offsetof(struct machine_bus_dmamap, dm_segs) + sizeof(bus_dma_segment_t));

int
probe_dma_sync(void)
{
    struct machine_bus_dma_tag tag = {._flags = BUS_DMA_COHERENT};
    bus_dmamap_t map = &fixture.map;
    unsigned char source[16], bounce[16];
    u_long copies;
    int ok = 1;

    memset(&fixture, 0, sizeof(fixture));
    map->dm_mapsize = sizeof(source);
    map->dm_nsegs = 2;
    map->_dm_nused = 2;
    for (int i = 0; i < 2; i++) {
        map->dm_segs[i].ds_len = 8;
        map->dm_segs[i]._ds_vaddr = (vaddr_t)&source[i * 8];
        map->dm_segs[i]._ds_bounce_va = (vaddr_t)&bounce[i * 8];
    }
    for (int i = 0; i < 16; i++) {
        source[i] = i;
        bounce[i] = 0xaa;
    }
    copies = bus_dma_bounces;
    _dmamap_sync(&tag, map, 4, 8, BUS_DMASYNC_PREWRITE);
    ok &= bus_dma_bounces == copies + 2;
    for (int i = 0; i < 16; i++) {
        ok &= source[i] == i;
        ok &= bounce[i] == (i >= 4 && i < 12 ? i : 0xaa);
        bounce[i] = 0x80 + i;
    }
    _dmamap_sync(&tag, map, 6, 6, BUS_DMASYNC_POSTREAD);
    ok &= bus_dma_bounces == copies + 4;
    for (int i = 0; i < 16; i++)
        ok &= source[i] == (i >= 6 && i < 12 ? 0x80 + i : i);
    _dmamap_sync(&tag, map, 0, 16, BUS_DMASYNC_PREREAD);
    _dmamap_sync(&tag, map, 0, 16, BUS_DMASYNC_POSTWRITE);
    _dmamap_sync(&tag, map, 16, 0, BUS_DMASYNC_PREWRITE);
    ok &= bus_dma_bounces == copies + 4;
    /* Mixed direct/bounced map: no copy for the direct segment. */
    map->dm_segs[1]._ds_bounce_va = (vaddr_t)-1;
    map->_dm_nused = 1;
    memset(source, 0x5a, sizeof(source));
    _dmamap_sync(&tag, map, 0, 16, BUS_DMASYNC_PREWRITE);
    ok &= bus_dma_bounces == copies + 5;
    for (int i = 0; i < 16; i++)
        ok &= bounce[i] == (i < 8 ? 0x5a : 0x80 + i);
    map->_dm_nused = 0;
    _dmamap_sync(&tag, map, 0, 16, BUS_DMASYNC_PREREAD | BUS_DMASYNC_PREWRITE);
    _dmamap_sync(&tag, map, 0, 16, BUS_DMASYNC_POSTREAD | BUS_DMASYNC_POSTWRITE);
    ok &= bus_dma_bounces == copies + 5;
    return ok;
}
