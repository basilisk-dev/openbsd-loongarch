/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/atomic.h>
#include <sys/pool.h>
#include <uvm/uvm_extern.h>
#include <machine/pte.h>
#include <machine/tlb.h>

#ifdef MULTIPROCESSOR
#error "Managed pmap mutations need SMP locking and shootdowns"
#endif

struct pool pmap_pv_pool;

void
pmap_remove_pv(paddr_t pa, pmap_t pm, vaddr_t va)
{
	struct vm_page *pg = PHYS_TO_VM_PAGE(pa);
	struct pv_entry *pv;

	KASSERT(pg != NULL);
	LIST_FOREACH(pv, &pg->mdpage.pv_list, pv_link) {
		if (pv->pv_pmap == pm && pv->pv_va == va) {
			LIST_REMOVE(pv, pv_link);
			pool_put(&pmap_pv_pool, pv);
			return;
		}
	}
	panic("pmap_remove_pv: missing reverse mapping");
}

/* Interrupts disabled. Kernel tables are grown in advance; user tables may
 * be allocated here without sleeping. Partial paths survive allocation failure.
 */
static pt_entry_t *
ensure_leaf(pmap_t pm, vaddr_t va)
{
	pt_entry_t *table = pm->pm_root;
	paddr_t pa;
	unsigned int index;
	int level;

	if (pm == pmap_kernel())
		return pmap_pte_lookup(pm, va);
	for (level = 3; level > 0; level--) {
		index = LA_PT_INDEX(va, level);
		pa = table[index];
		if (pa == 0) {
			pa = pmap_table_alloc(UVM_PLA_NOWAIT | UVM_PLA_USERESERVE);
			if (pa == 0)
				return NULL;
			__asm__ volatile("dbar 0" ::: "memory");
			table[index] = pa;
		}
		table = (pt_entry_t *)PHYS_TO_DMAP(pa);
	}
	return &table[LA_PT_INDEX(va, 0)];
}

int
pmap_enter(pmap_t pm, vaddr_t va, paddr_t pa, vm_prot_t prot, int flags)
{
	struct vm_page *pg;
	struct pv_entry *pv = NULL;
	pt_entry_t *pte, leaf, old;
	unsigned long state;
	int s;

	if ((va & PAGE_MASK) || (pa & ~(LA_PTE_PA_MASK | PMAP_NOCACHE | PMAP_DEVICE)) ||
	    (pm == pmap_kernel() ?
	    (va < VM_MIN_KERNEL_ADDRESS || va >= VM_MAX_KERNEL_ADDRESS) :
	    va >= VM_MAXUSER_ADDRESS))
		panic("pmap_enter: invalid address");
	s = splvm();
	state = loongarch_pmap_lock();
	pg = PHYS_TO_VM_PAGE(pa & LA_PTE_PA_MASK);
	if (pg != NULL) {
		pv = pool_get(&pmap_pv_pool, PR_NOWAIT);
		if (pv == NULL)
			goto nomem;
	}
	pte = ensure_leaf(pm, va);
	if (pte == NULL) {
		if (pv != NULL)
			pool_put(&pmap_pv_pool, pv);
		goto nomem;
	}
	old = *pte;
	if (old & LA_PTE_MANAGED)
		pmap_remove_pv(old & LA_PTE_PA_MASK, pm, va);
	if (!(old & LA_PTE_PRESENT))
		pm->pm_stats.resident_count++;
	if (old & LA_PTE_WIRED)
		pm->pm_stats.wired_count--;
	leaf = (pa & LA_PTE_PA_MASK) | LA_PTE_PRESENT;
	if (flags & PMAP_WIRED) {
		leaf |= LA_PTE_WIRED;
		pm->pm_stats.wired_count++;
	}
	if (prot & PROT_READ) leaf |= LA_PTE_READ;
	else leaf |= LA_PTE_NR;
	if (prot & PROT_WRITE) leaf |= LA_PTE_WRITE;
	if (prot & PROT_EXEC) leaf |= LA_PTE_EXEC;
	else leaf |= LA_PTE_NX;
	if (!(pa & (PMAP_NOCACHE | PMAP_DEVICE)))
		leaf |= LA_PTE_MAT_CC;
	if (pm == pmap_kernel()) {
		leaf |= LA_PTE_G;
		*(pt_entry_t *)((vaddr_t)pte ^ sizeof(*pte)) |= LA_PTE_G;
	} else
		leaf |= LA_PTE_PLV3;
	if (pg != NULL) {
		pv->pv_pmap = pm;
		pv->pv_va = va;
		LIST_INSERT_HEAD(&pg->mdpage.pv_list, pv, pv_link);
		leaf |= LA_PTE_MANAGED;
		/* flags describes the access that caused the mapping to be entered. */
		if (flags & (PROT_READ | PROT_WRITE | PROT_EXEC))
			atomic_setbits_int(&pg->pg_flags, PG_PMAP_REF);
		if (flags & PROT_WRITE)
			atomic_setbits_int(&pg->pg_flags, PG_PMAP_MOD);
	}
	if ((prot & (PROT_READ | PROT_WRITE | PROT_EXEC)) &&
	    (pg == NULL || (pg->pg_flags & PG_PMAP_REF)))
		leaf |= LA_PTE_V;
	if ((prot & PROT_WRITE) && (pg == NULL || (pg->pg_flags & PG_PMAP_MOD)))
		leaf |= LA_PTE_D;
	*pte = leaf;
	loongarch_pmap_invalidate();
	loongarch_pmap_unlock(state);
	splx(s);
	return 0;
nomem:
	loongarch_pmap_unlock(state);
	splx(s);
	if (!(flags & PMAP_CANFAIL))
		panic("pmap_enter: allocation failed");
	return ENOMEM;
}

void
pmap_remove(pmap_t pm, vaddr_t start, vaddr_t end)
{
	pt_entry_t *pte, old;
	unsigned long state;
	int s;

	if ((start & PAGE_MASK) || (end & PAGE_MASK) || end < start ||
	    (pm == pmap_kernel() ?
	    (start < VM_MIN_KERNEL_ADDRESS || end > VM_MAX_KERNEL_ADDRESS) :
	    end > VM_MAXUSER_ADDRESS))
		panic("pmap_remove: invalid range");
	s = splvm();
	state = loongarch_pmap_lock();
	while (start < end) {
		pte = pmap_pte_lookup(pm, start);
		if (pte == NULL) {
			pt_entry_t *table = pm->pm_root;
			paddr_t pa;
			vaddr_t span;
			int level;
			/* Skip the whole absent directory (up to 512 GiB), so
			 * destroying a sparse 47-bit address space is bounded. */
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
		old = *pte;
		if (old & LA_PTE_PRESENT) {
			if (old & LA_PTE_MANAGED)
				pmap_remove_pv(old & LA_PTE_PA_MASK, pm, start);
			pm->pm_stats.resident_count--;
			if (old & LA_PTE_WIRED)
				pm->pm_stats.wired_count--;
			*pte = pm == pmap_kernel() ? LA_PTE_G : 0;
		}
		start += PAGE_SIZE;
	}
	loongarch_pmap_invalidate();
	loongarch_pmap_unlock(state);
	splx(s);
}
