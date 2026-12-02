/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/atomic.h>
#include <machine/cpu.h>
#include <machine/pmap_lock.h>
#include <machine/tlb.h>

static struct cpu_info *volatile pmap_owner;

unsigned long
loongarch_pmap_lock(void)
{
	struct cpu_info *ci = curcpu();
	unsigned long state = intr_disable();

	if (pmap_owner == ci) {
		KASSERT(ci->ci_pmap_depth > 0);
		ci->ci_pmap_depth++;
		return state;
	}
	while (atomic_cas_ptr(&pmap_owner, NULL, ci) != NULL) {
		/* The owner can be waiting for this CPU's TLB acknowledgement. */
		loongarch_tlb_service();
		CPU_BUSY_CYCLE();
	}
	membar_enter();
	KASSERT(ci->ci_pmap_depth == 0);
	ci->ci_pmap_depth = 1;
	return state;
}

void
loongarch_pmap_unlock(unsigned long state)
{
	struct cpu_info *ci = curcpu();

	KASSERT((csr_read(LA_CSR_CRMD) & LA_CRMD_IE) == 0);
	KASSERT(pmap_owner == ci && ci->ci_pmap_depth > 0);
	if (--ci->ci_pmap_depth == 0) {
		membar_exit();
		pmap_owner = NULL;
	}
	intr_restore(state);
}
