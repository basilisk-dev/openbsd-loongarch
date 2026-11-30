/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>
#include <machine/pte.h>

/* Caller holds pm_mtx, or owns an unpublished pmap exclusively.
 * Directory pages must remain resident and mapped in the cached RAM window.
 */
pt_entry_t *
pmap_pte_lookup(pmap_t pm, vaddr_t va)
{
	pt_entry_t *table = pm->pm_root;
	paddr_t pa;
	int level;

	if (pm == pmap_kernel()) {
		if (va < VM_MIN_KERNEL_ADDRESS || va >= VM_MAX_KERNEL_ADDRESS)
			return NULL;
	} else if (va >= VM_MAXUSER_ADDRESS)
		return NULL;
	if (table == NULL)
		return NULL;
	for (level = 3; level > 0; level--) {
		pa = table[LA_PT_INDEX(va, level)];
		if (pa == 0)
			return NULL;
		KASSERT((pa & ~LA_PTE_PA_MASK) == 0);
		table = (pt_entry_t *)PHYS_TO_DMAP(pa);
	}
	return &table[LA_PT_INDEX(va, 0)];
}

int
pmap_extract_locked(pmap_t pm, vaddr_t va, paddr_t *pap)
{
	pt_entry_t *pte;
	paddr_t pa;

	if (pm == pmap_kernel() && va >= DMAP_MIN_ADDRESS &&
	    va < DMAP_MAX_ADDRESS) {
		pa = va - DMAP_MIN_ADDRESS;
	} else {
		pte = pmap_pte_lookup(pm, va);
		/* V can be clear on a resident mapping to track references. */
		if (pte == NULL || (*pte & LA_PTE_PRESENT) == 0)
			return 0;
		pa = (*pte & LA_PTE_PA_MASK) | (va & PAGE_MASK);
	}
	if (pap != NULL)
		*pap = pa;
	return 1;
}
