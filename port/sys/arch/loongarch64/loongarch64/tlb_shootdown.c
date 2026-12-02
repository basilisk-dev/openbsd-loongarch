/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/atomic.h>
#include <machine/cpu.h>
#include <machine/ipi.h>
#include <machine/tlb.h>

static volatile unsigned int shootdown_lock;

void
loongarch_tlb_service(void)
{
	struct cpu_info *ci = curcpu();
	unsigned long state = intr_disable();
	unsigned long request = atomic_load_long(&ci->ci_tlb_request);

	if (request != atomic_load_long(&ci->ci_tlb_done)) {
		membar_consumer();
		loongarch_tlb_flush_all();
		membar_producer();
		atomic_store_long(&ci->ci_tlb_done, request);
	}
	intr_restore(state);
}

void
loongarch_tlb_shootdown(struct cpu_info **targets, unsigned int count)
{
	unsigned int i;
	unsigned long state = intr_disable();

	/* A second sender may itself be a target of the lock owner's request.
	 * Service that request while waiting, even with interrupts masked.
	 */
	while (atomic_cas_uint(&shootdown_lock, 0, 1) != 0) {
		loongarch_tlb_service();
		CPU_BUSY_CYCLE();
	}
	membar_enter();
	for (i = 0; i < count; i++) {
		struct cpu_info *ci = targets[i];
		atomic_store_long(&ci->ci_tlb_request,
		    atomic_load_long(&ci->ci_tlb_request) + 1);
	}
	membar_producer();
	for (i = 0; i < count; i++) {
		if (targets[i] == curcpu())
			loongarch_tlb_service();
		else
			loongarch_ipi_send(targets[i]->ci_cpuid, LOONGARCH_IPI_TLB);
	}
	for (i = 0; i < count; i++) {
		struct cpu_info *ci = targets[i];
		while (atomic_load_long(&ci->ci_tlb_done) !=
		    atomic_load_long(&ci->ci_tlb_request)) {
			loongarch_tlb_service();
			CPU_BUSY_CYCLE();
		}
	}
	membar_exit();
	atomic_store_int(&shootdown_lock, 0);
	intr_restore(state);
}
