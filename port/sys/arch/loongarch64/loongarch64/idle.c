/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/ipi.h>

#ifdef MULTIPROCESSOR
#error "Idle requires secondary-CPU wakeup/IPI integration for SMP"
#endif

void loongarch_idle_wait(void);

void
cpu_idle_cycle(void)
{
	struct cpu_info *ci = curcpu();

	KASSERT(ci->ci_cpl == IPL_NONE);
	intr_disable();
	/* Recheck after masking interrupts: an IRQ could have queued work
	 * since the scheduler decided to call this function. */
	if (ci->ci_schedstate.spc_whichqs || ci->ci_want_resched || ci->ci_ipending) {
		intr_enable();
		return;
	}
	loongarch_idle_wait();
	/* The assembly enables interrupts, including when IRQ return bypasses
	 * the IDLE instruction. The MI idle loop expects them enabled. */
}

#ifdef MULTIPROCESSOR
void
cpu_kick(struct cpu_info *ci)
{
	loongarch_cpu_wake(ci);
}

void
cpu_unidle(struct cpu_info *ci)
{
	loongarch_cpu_wake(ci);
}
#endif
