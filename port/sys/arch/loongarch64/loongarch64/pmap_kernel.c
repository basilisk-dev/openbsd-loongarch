/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>
#include <machine/pte.h>
#include <machine/tlb.h>

#ifdef MULTIPROCESSOR
#error "Kernel pmap mutations require remote TLB shootdowns before SMP support"
#endif

/* Kernel page-table pages must be preallocated by bootstrap/growkernel.
 * These unmanaged, wired mappings neither allocate nor sleep. The shared
 * pmap lock serializes leaf and statistics updates across CPUs.
 */
void
pmap_kenter_pa(vaddr_t va, paddr_t pa, vm_prot_t prot)
{
	pmap_t pm = pmap_kernel();
	pt_entry_t *pte, *pair, leaf;
	unsigned long state;

	if ((va & PAGE_MASK) != 0 ||
	    (pa & ~(LA_PTE_PA_MASK | PMAP_NOCACHE | PMAP_DEVICE)) != 0)
		panic("pmap_kenter_pa: invalid address");
	state = loongarch_pmap_lock();
	pte = pmap_pte_lookup(pm, va);
	if (pte == NULL)
		panic("pmap_kenter_pa: page table not preallocated");
	if (*pte & LA_PTE_MANAGED)
		pmap_remove_pv(*pte & LA_PTE_PA_MASK, pm, va);
	leaf = (pa & LA_PTE_PA_MASK) | LA_PTE_PRESENT | LA_PTE_WIRED | LA_PTE_G;
	if (prot & (PROT_READ | PROT_WRITE | PROT_EXEC))
		leaf |= LA_PTE_V;
	if (prot & PROT_WRITE)
		leaf |= LA_PTE_D | LA_PTE_WRITE;
	if (prot & PROT_READ)
		leaf |= LA_PTE_READ;
	if (prot & PROT_EXEC)
		leaf |= LA_PTE_EXEC;
	if (!(prot & PROT_READ))
		leaf |= LA_PTE_NR;
	if (!(prot & PROT_EXEC))
		leaf |= LA_PTE_NX;
	if (!(pa & (PMAP_NOCACHE | PMAP_DEVICE)))
		leaf |= LA_PTE_MAT_CC;
	if (!(*pte & LA_PTE_PRESENT))
		pm->pm_stats.resident_count++;
	if (!(*pte & LA_PTE_WIRED))
		pm->pm_stats.wired_count++;
	/* A LoongArch TLB pair is global only if BOTH leaves have G set,
	 * including an absent sibling. Removal must preserve this bit. */
	pair = (pt_entry_t *)((vaddr_t)pte ^ sizeof(*pte));
	*pair |= LA_PTE_G;
	*pte = leaf;
	/* Prior misses can leave non-global invalid pairs under any ASID. */
	loongarch_pmap_invalidate();
	loongarch_pmap_unlock(state);
}

void
pmap_kremove(vaddr_t va, vsize_t len)
{
	pmap_t pm = pmap_kernel();
	pt_entry_t *pte;
	unsigned long state;

	if ((va & PAGE_MASK) || (len & PAGE_MASK) ||
	    va < VM_MIN_KERNEL_ADDRESS || va > VM_MAX_KERNEL_ADDRESS ||
	    len > VM_MAX_KERNEL_ADDRESS - va)
		panic("pmap_kremove: invalid range");
	state = loongarch_pmap_lock();
	for (; len != 0; va += PAGE_SIZE, len -= PAGE_SIZE) {
		pte = pmap_pte_lookup(pm, va);
		if (pte == NULL || !(*pte & LA_PTE_PRESENT))
			continue;
		if (*pte & LA_PTE_MANAGED)
			pmap_remove_pv(*pte & LA_PTE_PA_MASK, pm, va);
		pm->pm_stats.resident_count--;
		if (*pte & LA_PTE_WIRED)
			pm->pm_stats.wired_count--;
		*pte = LA_PTE_G;
		loongarch_pmap_invalidate();
	}
	loongarch_pmap_unlock(state);
}

void
pmap_update(pmap_t pm)
{
	/* Conservative broadcast synchronization until targeted batching exists. */
	unsigned long state = loongarch_pmap_lock();
	(void)pm;
	loongarch_pmap_invalidate();
	loongarch_pmap_unlock(state);
}
