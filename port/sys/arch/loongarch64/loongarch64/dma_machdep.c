/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <uvm/uvm_extern.h>
#include <machine/bus.h>

/* Preserve low RAM for devices that have not advertised 64-bit addressing. */
struct uvm_constraint_range dma_constraint = {0, 0xffffffffUL};
struct uvm_constraint_range *uvm_md_constraints[] = {&dma_constraint, NULL};

struct machine_bus_dma_tag loongarch64_dma_tag = {
	._flags = BUS_DMA_COHERENT,
	._low = 0, ._high = (paddr_t)-1,
	._dmamap_create = _dmamap_create,
	._dmamap_destroy = _dmamap_destroy,
	._dmamap_load = _dmamap_load,
	._dmamap_load_mbuf = _dmamap_load_mbuf,
	._dmamap_load_uio = _dmamap_load_uio,
	._dmamap_load_raw = _dmamap_load_raw,
	._dmamap_load_buffer = _dmamap_load_buffer,
	._dmamap_unload = _dmamap_unload,
	._dmamap_sync = _dmamap_sync,
	._dmamem_alloc = _dmamem_alloc,
	._dmamem_alloc_range = _dmamem_alloc_range,
	._dmamem_free = _dmamem_free,
	._dmamem_map = _dmamem_map,
	._dmamem_unmap = _dmamem_unmap,
	._dmamem_mmap = _dmamem_mmap,
};
