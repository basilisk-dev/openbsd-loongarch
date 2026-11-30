/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>
#include <machine/pte.h>

/* The caller owns an inactive pmap with no remaining mapping references.
 * User tables are never shared between roots. Release children before parents.
 */
static void
release_table(paddr_t pa, int level, void (*freepage)(paddr_t, void *), void *arg)
{
	pt_entry_t *table = (pt_entry_t *)PHYS_TO_DMAP(pa);
	pt_entry_t entry;
	unsigned int i;

	KASSERT(pa != 0 && (pa & ~LA_PTE_PA_MASK) == 0);
	for (i = 0; i < LA_PT_ENTRIES; i++) {
		entry = table[i];
		if (level == 0) {
			if (entry & LA_PTE_PRESENT)
				panic("pmap_release_tables: live mapping");
		} else if (entry != 0) {
			table[i] = 0;
			release_table(entry, level - 1, freepage, arg);
		}
	}
	freepage(pa, arg);
}

void
pmap_release_tables(pmap_t pm, void (*freepage)(paddr_t, void *), void *arg)
{
	KASSERT(pm != pmap_kernel());
	KASSERT(pm->pm_stats.resident_count == 0 && pm->pm_stats.wired_count == 0);
	release_table(pm->pm_rootpa, 3, freepage, arg);
	pm->pm_root = NULL;
	pm->pm_rootpa = 0;
}
