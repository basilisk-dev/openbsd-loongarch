/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/cpu.h>

#define CPU_IRQ_MASK 0x1fffUL

void
intr_barrier(void *cookie)
{
	KASSERT(curcpu()->ci_idepth == 0);
#ifdef MULTIPROCESSOR
	/* All device interrupts currently target the primary CPU. A remote
	 * caller must wait until it has completed any interrupt callback.
	 * Revisit the target when per-handler interrupt affinity is added.
	 */
	sched_barrier(&cpu_info_primary);
#endif
	/* On the target CPU, process context already follows any previously
	 * entered callback. Future delivery is controlled by the source mask.
	 */
	__asm__ volatile("dbar 0" ::: "memory");
}

static const int softipl[NSOFTINTR] = {
	IPL_SOFTCLOCK, IPL_SOFTNET, IPL_SOFTTTY
};

/* All callers hold local interrupts disabled. Preserve ECFG's vector fields. */
static void
setipl(int level)
{
	struct cpu_info *ci = curcpu();
	unsigned long mask;

	KASSERT(level >= IPL_NONE && level < NIPL);
	ci->ci_cpl = level;
	mask = ci->ci_intenabled & ci->ci_iplmask[level];
	csr_write(LA_CSR_ECFG, (csr_read(LA_CSR_ECFG) & ~CPU_IRQ_MASK) | mask);
}

/* Configure one local CPU interrupt input. External controllers must also
 * program their own source masks/routing; this is not device attachment.
 */
void
loongarch_intr_enable(int irq, int level)
{
	struct cpu_info *ci = curcpu();
	unsigned long state;
	uint32_t bit;
	int i;

	if (irq < 2 || irq > 12 || level <= IPL_NONE || level >= NIPL)
		panic("loongarch_intr_enable: invalid interrupt priority");
	state = intr_disable();
	bit = 1U << irq;
	for (i = 0; i < NIPL; i++) {
		ci->ci_iplmask[i] &= ~bit;
		if (i < level)
			ci->ci_iplmask[i] |= bit;
	}
	ci->ci_intenabled |= bit;
	setipl(ci->ci_cpl);
	intr_restore(state);
}

void
loongarch_intr_disable(int irq)
{
	struct cpu_info *ci = curcpu();
	unsigned long state;

	if (irq < 2 || irq > 12)
		panic("loongarch_intr_disable: invalid interrupt");
	state = intr_disable();
	ci->ci_intenabled &= ~(1U << irq);
	setipl(ci->ci_cpl);
	intr_restore(state);
}

int
splraise(int level)
{
	unsigned long state = intr_disable();
	int old = curcpu()->ci_cpl;

	KASSERT(level >= IPL_NONE && level < NIPL);
	if (level > old)
		setipl(level);
	intr_restore(state);
	return old;
}

void
splx(int level)
{
	struct cpu_info *ci = curcpu();
	unsigned long state = intr_disable();
	int si;

	KASSERT(level >= IPL_NONE && level < NIPL);
	for (;;) {
		for (si = NSOFTINTR - 1; si >= 0; si--)
			if (softipl[si] > level && (ci->ci_ipending & (1U << si)))
				break;
		if (si < 0)
			break;
		ci->ci_ipending &= ~(1U << si);
		setipl(softipl[si]);
		intr_restore(state);
		softintr_dispatch(si);
		state = intr_disable();
	}
	setipl(level);
	intr_restore(state);
}

int
spllower(int level)
{
	int old = curcpu()->ci_cpl;

	splx(level);
	return old;
}

void
softintr(int si)
{
	unsigned long state;

	KASSERT(si >= 0 && si < NSOFTINTR);
	state = intr_disable();
	curcpu()->ci_ipending |= 1U << si;
	intr_restore(state);
}

#ifdef DIAGNOSTIC
void
loongarch_splassert_check(int want, const char *func)
{
	struct cpu_info *ci = curcpu();

	if (ci->ci_cpl < want) {
		splassert_fail(want, ci->ci_cpl, func);
		(void)splraise(want);
	}
	if (want == IPL_NONE && ci->ci_idepth != 0)
		splassert_fail(-1, ci->ci_idepth, func);
}
#endif
