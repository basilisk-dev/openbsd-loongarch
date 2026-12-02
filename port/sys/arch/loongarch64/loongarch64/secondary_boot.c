/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>
#include <machine/ipi.h>
#include <machine/pmap_lock.h>
#include <machine/secondary.h>
#include <machine/tlb.h>
#include <machine/timer.h>

#ifdef LOONGARCH_AP_HATCH
/* Controlled kernel-entry stage. Secondary CPUs check their local timer, then service only IPIs; they are
 * deliberately excluded from the MI scheduler until full SMP integration.
 * CPU state, startup record and stack remain allocated for the CPU lifetime.
 */
extern void loongarch_exception(void);
extern void loongarch_idle_wait(void);

static void
secondary_ipi(void *arg, unsigned int pending, struct trapframe *tf)
{
	KASSERT(arg == curcpu());
	KASSERT((pending & ~(LOONGARCH_IPI_TLB | LOONGARCH_IPI_WAKE)) == 0);
	if (pending & LOONGARCH_IPI_TLB)
		loongarch_tlb_service();
}

struct secondary_clock_check {
	struct cpu_info *ci;
	volatile unsigned int ticks;
};

static void
secondary_clock(void *arg, struct trapframe *tf)
{
	struct secondary_clock_check *check = arg;
	struct cpu_info *ci = curcpu();

	loongarch_timer_stop();
	KASSERT(ci == check->ci && ci->ci_cpl == IPL_CLOCK);
	KASSERT(ci->ci_idepth == 1 && !CLKF_USERMODE(tf));
	KASSERT(ci->ci_curproc == NULL);
	KASSERT(check->ticks < 4);
	if (++check->ticks < 4)
		loongarch_timer_rearm(NULL, 1000000);
}

static void
secondary_wait(struct cpu_info *ci)
{
	struct secondary_clock_check check = { ci, 0 };

	KASSERT(ci == curcpu() && ci->ci_self == ci);
	KASSERT(ci->ci_curproc == NULL && ci->ci_curpm == pmap_kernel());
	loongarch_ipi_init(LOONGARCH_IPI_TLB | LOONGARCH_IPI_WAKE,
	    secondary_ipi, ci);
	loongarch_pmap_cpu_register();
	/* Exercise real exception entry and per-CPU timer dispatch before
	 * parking. No MI clockqueue or scheduler state exists on this AP yet.
	 */
	loongarch_timer_stop();
	loongarch_cpu_intr_establish(11, IPL_CLOCK, secondary_clock, &check);
	splx(IPL_NONE);
	loongarch_timer_rearm(NULL, 1000000);
	for (;;) {
		intr_disable();
		if (check.ticks == 4)
			break;
		loongarch_idle_wait();
	}
	splhigh();
	loongarch_timer_stop();
	loongarch_cpu_intr_disestablish(11);
	__asm__ volatile("dbar 0" ::: "memory");
	ci->ci_hatch_state = 1;
	/* IPL_HIGH admits only the higher-priority IPI input. No timer, UVM,
	 * scheduler, allocation or process work runs on this CPU yet.
	 */
	for (;;) {
		intr_disable();
		loongarch_idle_wait();
	}
}

static paddr_t
secondary_pa(vaddr_t va)
{
	paddr_t pa;
	if (!pmap_extract(pmap_kernel(), va, &pa))
		panic("secondary_boot: unmapped startup address");
	return pa;
}

void
loongarch_secondary_boot(unsigned int id)
{
	struct cpu_info *ci;
	struct loongarch_secondary *record;
	void *stack;
	paddr_t entry, recordpa;
	unsigned int retry;

	KASSERT(id != curcpu()->ci_cpuid);
	/* Publish timer conversion parameters before starting any AP. */
	if (loongarch_timer_frequency == 0)
		loongarch_timer_init();
	ci = km_alloc(round_page(sizeof(*ci)), &kv_any, &kp_zero, &kd_waitok);
	stack = km_alloc(USPACE, &kv_any, &kp_zero, &kd_waitok);
	/* One page ensures the physically read record never straddles pages. */
	record = km_alloc(PAGE_SIZE, &kv_any, &kp_zero, &kd_waitok);
	ci->ci_self = ci;
	ci->ci_cpuid = id;
	ci->ci_cpl = IPL_HIGH;
	ci->ci_curpm = pmap_kernel();
	*record = (struct loongarch_secondary){
	    pmap_kernel()->pm_rootpa,
	    secondary_pa((vaddr_t)loongarch_tlb_refill),
	    (vaddr_t)loongarch_exception,
	    (vaddr_t)stack + USPACE - 16,
	    (vaddr_t)ci, (vaddr_t)secondary_wait
	};
	entry = secondary_pa((vaddr_t)loongarch_secondary_entry);
	recordpa = secondary_pa((vaddr_t)record);
	for (retry = 0; retry < 10000 && ci->ci_hatch_state == 0; retry++) {
		loongarch_ipi_boot_arg(id, entry, recordpa);
		loongarch_tlb_service();
		delay(100);
	}
	if (ci->ci_hatch_state == 0)
		panic("secondary_boot: CPU %u entry timeout", id);
	__asm__ volatile("dbar 0" ::: "memory");
	printf("CPU %u: local timer checked, 4 interrupts at IPL_CLOCK\n", id);
	printf("CPU %u: kernel entry, TLB IPI ready, scheduler parked\n", id);
}
#endif
