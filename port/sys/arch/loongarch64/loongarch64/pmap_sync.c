/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/cpu.h>
#include <machine/pmap_lock.h>
#include <machine/tlb.h>

/* Startup-only registration; pointer and online lifetime are permanent.
 * The shared pmap lock serializes registration, mutations and pmap_switch.
 * A conservative broadcast avoids ASID/active-set races during bring-up.
 */
static struct cpu_info *pmap_cpus[LOONGARCH_MAXCPUS];
static unsigned int pmap_ncpus;

void
loongarch_pmap_cpu_register(void)
{
	struct cpu_info *ci = curcpu();
	unsigned long state = loongarch_pmap_lock();
	unsigned int i;

	if (ci->ci_ipi_handler == NULL || !(ci->ci_ipi_mask & LOONGARCH_IPI_TLB))
		panic("pmap_cpu_register: TLB IPI not ready");
	for (i = 0; i < pmap_ncpus; i++)
		if (pmap_cpus[i] == ci || pmap_cpus[i]->ci_cpuid == ci->ci_cpuid)
			panic("pmap_cpu_register: duplicate CPU");
	if (pmap_ncpus == nitems(pmap_cpus))
		panic("pmap_cpu_register: too many CPUs");
	loongarch_tlb_flush_all();
	pmap_cpus[pmap_ncpus++] = ci;
	loongarch_pmap_unlock(state);
}

void
loongarch_pmap_invalidate(void)
{
	KASSERT(curcpu()->ci_pmap_depth > 0);
	/* Before CPU registration, bootstrap and UP still need a local flush. */
	loongarch_tlb_flush_all();
	if (pmap_ncpus)
		loongarch_tlb_shootdown(pmap_cpus, pmap_ncpus);
}

int
loongarch_pmap_remote_active(struct pmap *pm)
{
	unsigned int i;

	KASSERT(curcpu()->ci_pmap_depth > 0);
	for (i = 0; i < pmap_ncpus; i++)
		if (pmap_cpus[i] != curcpu() && pmap_cpus[i]->ci_curpm == pm)
			return 1;
	return 0;
}
