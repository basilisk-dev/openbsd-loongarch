/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>
#include <machine/pte.h>

/* Contiguous range for which every leaf table is allocated. */
vaddr_t pmap_maxkvaddr = VM_MIN_KERNEL_ADDRESS;

/* Caller serializes growth. Allocation must not sleep. Successfully installed
 * directories survive allocation failure and are reused by the next attempt.
 * Tables in the kernel pmap live for the lifetime of the kernel.
 */
vaddr_t
pmap_growkernel_alloc(vaddr_t end, int (*allocpage)(void *, paddr_t *), void *arg)
{
	pt_entry_t *table, *child;
	paddr_t pa;
	unsigned int idx;
	int level;

	if (end > VM_MAX_KERNEL_ADDRESS)
		panic("pmap_growkernel: kernel address space exhausted");
	if (pmap_kernel()->pm_root == NULL)
		panic("pmap_growkernel: no bootstrap root");
	while (pmap_maxkvaddr < end) {
		table = pmap_kernel()->pm_root;
		for (level = 3; level > 0; level--) {
			idx = LA_PT_INDEX(pmap_maxkvaddr, level);
			pa = table[idx];
			if (pa == 0) {
				if (!allocpage(arg, &pa))
					return pmap_maxkvaddr;
				if (pa == 0 || (pa & ~LA_PTE_PA_MASK))
					panic("pmap_growkernel: invalid table address");
				child = (pt_entry_t *)PHYS_TO_DMAP(pa);
				if (level == 1) {
					for (idx = 0; idx < LA_PT_ENTRIES; idx++)
						child[idx] = LA_PTE_G;
				} else
					memset(child, 0, PAGE_SIZE);
				/* Refill may see the pointer as soon as it is published. */
				__asm__ volatile("dbar 0" ::: "memory");
				table[LA_PT_INDEX(pmap_maxkvaddr, level)] = pa;
			}
			table = (pt_entry_t *)PHYS_TO_DMAP(pa);
		}
		/* Each leaf table covers 512 pages, including an unaligned end. */
		pmap_maxkvaddr = (pmap_maxkvaddr + (1UL << 21)) &
		    ~((1UL << 21) - 1);
	}
	return pmap_maxkvaddr;
}
