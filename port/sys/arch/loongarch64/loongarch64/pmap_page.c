/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>

/* Bootstrap must install the coherent, PLV0-only RAM direct window first. */
void
pmap_zero_page(struct vm_page *pg)
{
	paddr_t pa = VM_PAGE_TO_PHYS(pg);
	KASSERT((pa & PAGE_MASK) == 0);
	KASSERT(pa < DMAP_MAX_ADDRESS - DMAP_MIN_ADDRESS);
	memset((void *)PHYS_TO_DMAP(pa), 0, PAGE_SIZE);
}

void
pmap_copy_page(struct vm_page *src, struct vm_page *dst)
{
	paddr_t spa = VM_PAGE_TO_PHYS(src), dpa = VM_PAGE_TO_PHYS(dst);
	KASSERT((spa & PAGE_MASK) == 0 && (dpa & PAGE_MASK) == 0);
	KASSERT(spa < DMAP_MAX_ADDRESS - DMAP_MIN_ADDRESS);
	KASSERT(dpa < DMAP_MAX_ADDRESS - DMAP_MIN_ADDRESS);
	memcpy((void *)PHYS_TO_DMAP(dpa), (void *)PHYS_TO_DMAP(spa), PAGE_SIZE);
}
