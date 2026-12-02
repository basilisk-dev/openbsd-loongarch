/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/atomic.h>
#include <uvm/uvm_extern.h>
#include <machine/pte.h>
#include <machine/tlb.h>

#ifdef MULTIPROCESSOR
#error "Pmap protection requires SMP locking and remote TLB shootdowns"
#endif

/* The shared pmap lock serializes PV and leaf mutations.
 * Hardware never writes these PTEs: reference and dirty bits are emulated.
 */
int
pmap_fault_fixup(pmap_t pm, vaddr_t va, vm_prot_t access)
{
	struct vm_page *pg;
	pt_entry_t *pte, old, leaf;
	unsigned long state;
	int s, fixed = 0;

	s = splvm();
	state = loongarch_pmap_lock();
	pte = pmap_pte_lookup(pm, va);
	if (pte == NULL)
		goto out;
	old = *pte;
	if (!(old & LA_PTE_PRESENT) || access == 0 ||
	    (access & ~(PROT_READ | PROT_WRITE | PROT_EXEC)) ||
	    ((access & PROT_READ) && !(old & LA_PTE_READ)) ||
	    ((access & PROT_WRITE) && !(old & LA_PTE_WRITE)) ||
	    ((access & PROT_EXEC) && !(old & LA_PTE_EXEC)))
		goto out;
	leaf = old | LA_PTE_V;
	if (access & PROT_WRITE)
		leaf |= LA_PTE_D;
	/* A genuine protection fault must reach UVM rather than retry forever. */
	if (leaf == old)
		goto out;
	if (old & LA_PTE_MANAGED) {
		pg = PHYS_TO_VM_PAGE(old & LA_PTE_PA_MASK);
		KASSERT(pg != NULL);
		atomic_setbits_int(&pg->pg_flags, PG_PMAP_REF |
		    ((access & PROT_WRITE) ? PG_PMAP_MOD : 0));
	}
	*pte = leaf;
	loongarch_pmap_invalidate();
	fixed = 1;
out:
	loongarch_pmap_unlock(state);
	splx(s);
	return fixed;
}

boolean_t
pmap_is_modified(struct vm_page *pg)
{
	return (pg->pg_flags & PG_PMAP_MOD) != 0;
}

boolean_t
pmap_is_referenced(struct vm_page *pg)
{
	return (pg->pg_flags & PG_PMAP_REF) != 0;
}

static boolean_t
clear_page_bit(struct vm_page *pg, unsigned int flag, pt_entry_t bits)
{
	struct pv_entry *pv;
	pt_entry_t *pte;
	unsigned long state;
	boolean_t was_set;
	int s;

	s = splvm();
	state = loongarch_pmap_lock();
	was_set = (pg->pg_flags & flag) != 0;
	atomic_clearbits_int(&pg->pg_flags, flag);
	LIST_FOREACH(pv, &pg->mdpage.pv_list, pv_link) {
		pte = pmap_pte_lookup(pv->pv_pmap, pv->pv_va);
		KASSERT(pte != NULL && (*pte & LA_PTE_MANAGED));
		*pte &= ~bits;
	}
	loongarch_pmap_invalidate();
	loongarch_pmap_unlock(state);
	splx(s);
	return was_set;
}

boolean_t
pmap_clear_modify(struct vm_page *pg)
{
	return clear_page_bit(pg, PG_PMAP_MOD, LA_PTE_D);
}

boolean_t
pmap_clear_reference(struct vm_page *pg)
{
	return clear_page_bit(pg, PG_PMAP_REF, LA_PTE_V | LA_PTE_D);
}

void
pmap_protect(pmap_t pm, vaddr_t start, vaddr_t end, vm_prot_t prot)
{
	pt_entry_t *pte, leaf;
	unsigned long state;
	int s;

	if ((prot & (PROT_READ | PROT_WRITE | PROT_EXEC)) == 0) {
		pmap_remove(pm, start, end);
		return;
	}
	if ((start & PAGE_MASK) || (end & PAGE_MASK) || end < start ||
	    (pm == pmap_kernel() ?
	    (start < VM_MIN_KERNEL_ADDRESS || end > VM_MAX_KERNEL_ADDRESS) :
	    end > VM_MAXUSER_ADDRESS))
		panic("pmap_protect: invalid range");
	s = splvm();
	state = loongarch_pmap_lock();
	while (start < end) {
		pte = pmap_pte_lookup(pm, start);
		if (pte == NULL) {
			pt_entry_t *table = pm->pm_root;
			paddr_t pa;
			vaddr_t span;
			int level;
			for (level = 3; level > 0; level--) {
				pa = table[LA_PT_INDEX(start, level)];
				if (pa == 0)
					break;
				table = (pt_entry_t *)PHYS_TO_DMAP(pa);
			}
			KASSERT(level > 0);
			span = 1UL << (12 + 9 * level);
			start = (start + span) & ~(span - 1);
			continue;
		}
		leaf = *pte;
		if (leaf & LA_PTE_PRESENT) {
			if (!(prot & PROT_READ)) {
				leaf &= ~LA_PTE_READ;
				leaf |= LA_PTE_NR;
			}
			if (!(prot & PROT_WRITE))
				leaf &= ~(LA_PTE_WRITE | LA_PTE_D);
			if (!(prot & PROT_EXEC)) {
				leaf &= ~LA_PTE_EXEC;
				leaf |= LA_PTE_NX;
			}
			if (!(leaf & (LA_PTE_READ | LA_PTE_WRITE | LA_PTE_EXEC)))
				leaf &= ~(LA_PTE_V | LA_PTE_D);
			*pte = leaf;
		}
		start += PAGE_SIZE;
	}
	loongarch_pmap_invalidate();
	loongarch_pmap_unlock(state);
	splx(s);
}

void
pmap_page_protect(struct vm_page *pg, vm_prot_t prot)
{
	struct pv_entry *pv, *next;
	unsigned long state;
	int s;

	s = splvm();
	state = loongarch_pmap_lock();
	/* Removal frees the current PV; retain its successor before calling. */
	LIST_FOREACH_SAFE(pv, &pg->mdpage.pv_list, pv_link, next)
		pmap_protect(pv->pv_pmap, pv->pv_va, pv->pv_va + PAGE_SIZE, prot);
	loongarch_pmap_unlock(state);
	splx(s);
}

void
pmap_unwire(pmap_t pm, vaddr_t va)
{
	pt_entry_t *pte;
	unsigned long state;
	int s;

	s = splvm();
	state = loongarch_pmap_lock();
	pte = pmap_pte_lookup(pm, va);
	KASSERT(pte != NULL && (*pte & LA_PTE_PRESENT));
	if (*pte & LA_PTE_WIRED) {
		*pte &= ~LA_PTE_WIRED;
		pm->pm_stats.wired_count--;
	}
	loongarch_pmap_unlock(state);
	splx(s);
}
