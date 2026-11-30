/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/cpu.h>

#ifdef MULTIPROCESSOR
#error "CPU interrupt handler registration needs per-CPU SMP setup"
#endif

struct cpu_intrhand {
	void (*func)(void *, struct trapframe *);
	void *arg;
	int ipl;
};
static struct cpu_intrhand handlers[13];

/* Called on the target CPU. A controller sharing an input demultiplexes it
 * in its callback. Registration is static and does not allocate or sleep.
 */
void
loongarch_cpu_intr_establish(int irq, int ipl,
    void (*func)(void *, struct trapframe *), void *arg)
{
	unsigned long state;

	if (irq < 2 || irq > 12 || ipl <= IPL_NONE || ipl >= NIPL || func == NULL)
		panic("cpu_intr_establish: invalid input");
	state = intr_disable();
	if (handlers[irq].func != NULL)
		panic("cpu_intr_establish: input already attached");
	handlers[irq].arg = arg;
	handlers[irq].ipl = ipl;
	handlers[irq].func = func;
	loongarch_intr_enable(irq, ipl);
	intr_restore(state);
}

void
loongarch_cpu_intr_disestablish(int irq)
{
	unsigned long state;

	if (irq < 2 || irq > 12 || curcpu()->ci_idepth != 0)
		panic("cpu_intr_disestablish: invalid context");
	state = intr_disable();
	loongarch_intr_disable(irq);
	handlers[irq].func = NULL;
	handlers[irq].arg = NULL;
	intr_restore(state);
}

/* Trap entry owns ci_idepth. Return with interrupts disabled. Each handler
 * must acknowledge its source before returning; higher IPLs may nest.
 */
void
loongarch_cpu_intr(struct trapframe *tf)
{
	extern char loongarch_idle_instruction[], loongarch_idle_resume[];
	unsigned long pending;
	int irq, best, oldipl;

	KASSERT((csr_read(LA_CSR_CRMD) & LA_CRMD_IE) == 0);
	/* An IRQ arriving after interrupts were enabled but before IDLE must
	 * return to the scheduler, even if its handler consumed the only event. */
	if ((tf->tf_prmd & LA_PRMD_PPLV) == 0 &&
	    tf->tf_era == (vaddr_t)loongarch_idle_instruction)
		tf->tf_era = (vaddr_t)loongarch_idle_resume;
	for (;;) {
		pending = csr_read(LA_CSR_ESTAT) & csr_read(LA_CSR_ECFG) & 0x1ffc;
		if (pending == 0)
			return;
		best = -1;
		for (irq = 2; irq <= 12; irq++) {
			if (!(pending & (1UL << irq)))
				continue;
			if (handlers[irq].func == NULL) {
				loongarch_intr_disable(irq);
				panic("unattached CPU interrupt %d", irq);
			}
			if (best < 0 || handlers[irq].ipl > handlers[best].ipl)
				best = irq;
		}
		oldipl = splraise(handlers[best].ipl);
		intr_enable();
		handlers[best].func(handlers[best].arg, tf);
		intr_disable();
		splx(oldipl);
	}
}
