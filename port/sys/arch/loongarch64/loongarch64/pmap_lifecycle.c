/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/pool.h>
#include <sys/atomic.h>
#include <uvm/uvm_extern.h>
#include <machine/pte.h>
#include <machine/tlb.h>

#ifdef MULTIPROCESSOR
#error "Pmap destruction needs remote active-CPU tracking"
#endif

static struct pool pmap_pool;

/* User page-table pages come from pglistalloc, independent of kernel VA.
 * Physical zero is excluded because directory zero means absent.
 */
paddr_t
pmap_table_alloc(int flags)
{
	struct pglist list;
	struct vm_page *pg;

	TAILQ_INIT(&list);
	if (uvm_pglistalloc(PAGE_SIZE, PAGE_SIZE,
	    DMAP_MAX_ADDRESS - DMAP_MIN_ADDRESS - 1, PAGE_SIZE, 0, &list, 1,
	    flags | UVM_PLA_ZERO) != 0)
		return 0;
	pg = TAILQ_FIRST(&list);
	TAILQ_REMOVE(&list, pg, pageq);
	return VM_PAGE_TO_PHYS(pg);
}

void
pmap_table_free(paddr_t pa)
{
	struct pglist list;
	struct vm_page *pg = PHYS_TO_VM_PAGE(pa);

	KASSERT(pg != NULL);
	TAILQ_INIT(&list);
	TAILQ_INSERT_TAIL(&list, pg, pageq);
	uvm_pglistfree(&list);
}

void
pmap_init(void)
{
	pool_init(&pmap_pv_pool, sizeof(struct pv_entry), 0, IPL_VM, 0, "pv", NULL);
	pool_init(&pmap_pool, sizeof(struct pmap), 0, IPL_NONE, 0, "pmap", NULL);
}

void
pmap_init_percpu(void)
{
	pool_cache_init(&pmap_pool);
	pool_cache_init(&pmap_pv_pool);
}

pmap_t
pmap_create(void)
{
	pmap_t pm;

	pm = pool_get(&pmap_pool, PR_WAITOK | PR_ZERO);
	mtx_init(&pm->pm_mtx, IPL_VM);
	pm->pm_refs = 1;
	pm->pm_rootpa = pmap_table_alloc(UVM_PLA_WAITOK);
	if (pm->pm_rootpa == 0)
		panic("pmap_create: cannot allocate root");
	pm->pm_root = (uint64_t *)PHYS_TO_DMAP(pm->pm_rootpa);
	/* Kernel translations use PGDH; nothing from the kernel root is copied. */
	return pm;
}

void
pmap_reference(pmap_t pm)
{
	KASSERT(pm->pm_refs != 0);
	atomic_inc_int(&pm->pm_refs);
}

static void
free_table(paddr_t pa, void *arg)
{
	(void)arg;
	pmap_table_free(pa);
}

void
pmap_destroy(pmap_t pm)
{
	unsigned long state;
	unsigned int i;

	KASSERT(pm->pm_refs != 0);
	if (atomic_dec_int_nv(&pm->pm_refs) != 0)
		return;
	if (pm == pmap_kernel() || pm->pm_stats.resident_count != 0 ||
	    pm->pm_stats.wired_count != 0)
		panic("pmap_destroy: nonempty or kernel pmap");
	for (i = LA_PT_ENTRIES / 2; i < LA_PT_ENTRIES; i++)
		KASSERT(pm->pm_root[i] == 0);
	state = loongarch_pmap_lock();
	if (loongarch_pmap_remote_active(pm))
		panic("pmap_destroy: active on a remote CPU");
	if (curcpu()->ci_curpm == pm)
		pmap_switch(pmap_kernel());
	loongarch_pmap_invalidate();
	loongarch_pmap_unlock(state);
	pmap_release_tables(pm, free_table, NULL);
	pool_put(&pmap_pool, pm);
}
