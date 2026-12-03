/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/cpu.h>
#include <machine/pmap_lock.h>
#include <machine/tlb.h>

/* Startup-only registration; pointer and online lifetime are permanent.
 * The shared pmap lock serializes registration and mutations. Switching
 * retains a pmap reference and disables local interrupts; see pmap_activate.c.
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
		if (pmap_cpus[i] == ci || pmap_cpus[i]->ci_hwid == ci->ci_hwid)
			panic("pmap_cpu_register: duplicate CPU");
	if (pmap_ncpus == nitems(pmap_cpus))
		panic("pmap_cpu_register: too many CPUs");
	/* Hardware IDs address IPIs, not MI per-CPU arrays. Registration is
	 * permanent and precedes any MI lock/scheduler work on a secondary.
	 * The boot CPU registers first and retains software index zero.
	 */
	ci->ci_cpuid = pmap_ncpus;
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
