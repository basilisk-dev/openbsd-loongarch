/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/atomic.h>
#include <machine/bus.h>

extern u_long bus_dma_bounces;

/* QEMU virt devices are coherent. Noncoherent tags must supply their own
 * cache-maintenance implementation; a map flag cannot make a device coherent.
 */
void
_dmamap_sync(bus_dma_tag_t t, bus_dmamap_t map, bus_addr_t offset,
    bus_size_t length, int ops)
{
	bus_dma_segment_t *s;
	bus_size_t part;
	vaddr_t source, bounce;

	if (!(t->_flags & BUS_DMA_COHERENT))
		panic("_dmamap_sync: noncoherent DMA unsupported");
	if (offset > map->dm_mapsize || length > map->dm_mapsize - offset ||
	    (ops & ~(BUS_DMASYNC_PREREAD | BUS_DMASYNC_PREWRITE |
	    BUS_DMASYNC_POSTREAD | BUS_DMASYNC_POSTWRITE)))
		panic("_dmamap_sync: invalid range or operation");
	/* Order completion observations before reading device-written buffers. */
	__asm__ volatile("dbar 0" ::: "memory");
	if (map->_dm_nused != 0) {
		for (int i = 0; i < map->dm_nsegs && length; i++) {
			s = &map->dm_segs[i];
			if (offset >= s->ds_len) {
				offset -= s->ds_len;
				continue;
			}
			part = MIN(length, s->ds_len - offset);
			if (s->_ds_bounce_va != (vaddr_t)-1) {
				source = s->_ds_vaddr + offset;
				bounce = s->_ds_bounce_va + offset;
				if (ops & BUS_DMASYNC_PREWRITE) {
					memcpy((void *)bounce, (void *)source, part);
					atomic_inc_long(&bus_dma_bounces);
				}
				if (ops & BUS_DMASYNC_POSTREAD) {
					memcpy((void *)source, (void *)bounce, part);
					atomic_inc_long(&bus_dma_bounces);
				}
			}
			length -= part;
			offset = 0;
		}
		if (length)
			panic("_dmamap_sync: incomplete map");
	}
	/* Publish data and bounce copies before a driver rings the doorbell. */
	__asm__ volatile("dbar 0" ::: "memory");
}
