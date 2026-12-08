/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <sys/device.h>
#include <sys/atomic.h>
#include <uvm/uvm_extern.h>
#include <machine/mainbus.h>
#include <machine/ipi.h>
#include <machine/pmap_lock.h>
#include <machine/secondary.h>
#include <machine/tlb.h>
#include <machine/acpi_boot.h>
#ifdef DDB
#include <machine/db_machdep.h>
#define CPU_IPI_REASONS (LOONGARCH_IPI_TLB | LOONGARCH_IPI_WAKE | LOONGARCH_IPI_DDB)
#else
#define CPU_IPI_REASONS (LOONGARCH_IPI_TLB | LOONGARCH_IPI_WAKE)
#endif

struct cpu_info cpu_info_primary = {
	.ci_self = &cpu_info_primary,
	.ci_curproc = &proc0,
	.ci_curpm = &kernel_pmap_,
	.ci_cpl = IPL_HIGH,
};
struct cpu_info *cpu_info_list = &cpu_info_primary;
char cpu_model[64];
#ifdef MULTIPROCESSOR
struct cpu_info *cpu_info[MAXCPUS] = { &cpu_info_primary };
static void cpu_start_secondary(struct cpu_info *);
#endif

static int cpu_match(struct device *, void *, void *);
static void cpu_attach(struct device *, struct device *, void *);

const struct cfattach cpu_ca = {
	sizeof(struct device), cpu_match, cpu_attach
};
struct cfdriver cpu_cd = {NULL, "cpu", DV_DULL};

static int
cpu_match(struct device *parent, void *match, void *aux)
{
	struct mainbus_attach_args *ma = aux;
	if (strcmp(ma->ma_name, "cpu") != 0)
		return 0;
	if (ma->ma_cpuid == cpu_info_primary.ci_hwid)
		return cpu_info_primary.ci_dev == NULL;
#ifdef MULTIPROCESSOR
	return ncpus < MAXCPUS;
#else
	return 0;
#endif
}

/* Registered before publishing this CPU to the pmap invalidation registry.
 * Additional scheduler/FPU IPI reasons belong here when their protocols exist.
 */
static void
cpu_ipi(void *arg, unsigned int pending, struct trapframe *tf)
{
	struct cpu_info *ci = arg;

	KASSERT(ci == curcpu());
	KASSERT((pending & ~CPU_IPI_REASONS) == 0);
	if (pending & LOONGARCH_IPI_TLB)
		loongarch_tlb_service();
#ifdef DDB
	if (pending & LOONGARCH_IPI_DDB)
		db_mp_ipi(tf);
#endif
	/* WAKE only breaks IDLE; scheduler work was published by the sender. */
}

static void
cpu_acpi_id(struct cpu_info *ci)
{
	unsigned int i;
	ci->ci_acpi_proc_id = UINT32_MAX;
	if (!loongarch_acpi_platform)
		return;
	for (i = 0; i < loongarch_acpi_topology.ncores; i++)
		if (loongarch_acpi_topology.cores[i].id == ci->ci_hwid) {
			ci->ci_acpi_proc_id = loongarch_acpi_topology.cores[i].uid;
			return;
		}
	panic("cpu: no MADT processor UID");
}

static void
cpu_attach(struct device *parent, struct device *self, void *aux)
{
	struct cpu_info *ci = &cpu_info_primary;

#ifdef MULTIPROCESSOR
	struct mainbus_attach_args *ma = aux;
	struct cpu_info *last;

	if (ma->ma_cpuid != ci->ci_hwid) {
		ci = km_alloc(round_page(sizeof(*ci)), &kv_any, &kp_zero,
		    &kd_waitok);
		ci->ci_hwid = ma->ma_cpuid;
		cpu_acpi_id(ci);
		ci->ci_self = ci;
		ci->ci_dev = self;
		ci->ci_cpuid = ncpus;
		cpu_info[ncpus++] = ci;
		for (last = cpu_info_list; last->ci_next; last = last->ci_next)
			;
		last->ci_next = ci;
		clockqueue_init(&ci->ci_queue);
		sched_init_cpu(ci);
		loongarch_secondary_start(ci, cpu_start_secondary);
		KASSERT(cpu_info[ci->ci_cpuid] == ci);
		printf(": hardware ID %u, TLB IPI ready, scheduler waiting\n",
		    ci->ci_hwid);
		return;
	}
	ci->ci_flags = CPUF_PRIMARY | CPUF_PRESENT | CPUF_RUNNING;
#endif
	KASSERT(curcpu() == ci);
	cpu_acpi_id(ci);
	ci->ci_dev = self;
	snprintf(cpu_model, sizeof(cpu_model), "LoongArch64 processor 0x%08x",
	    cpucfg(0));
	/* CPU interrupt registration is static and safe at attachment IPL.
	 * Keep bootstrap on local flushes until this handler is installed.
	 */
	loongarch_ipi_init(CPU_IPI_REASONS, cpu_ipi, ci);
	loongarch_pmap_cpu_register();
	printf(": %s, TLB IPI ready\n", cpu_model);
}

#ifdef MULTIPROCESSOR
void cpu_startclock(void);
void loongarch_idle_wait(void);

static void
cpu_start_secondary(struct cpu_info *ci)
{
	KASSERT(ci == curcpu() && ci->ci_curproc == NULL);
	loongarch_ipi_init(CPU_IPI_REASONS, cpu_ipi, ci);
	loongarch_pmap_cpu_register();
	atomic_setbits_int(&ci->ci_flags, CPUF_PRESENT);
	membar_producer();
	ci->ci_hatch_state = 1;
	/* Registered CPUs must service shootdowns during the interval between
	 * device attachment and MI startup creating their idle processes.
	 */
	while (!(ci->ci_flags & CPUF_GO)) {
		intr_disable();
		if (!(ci->ci_flags & CPUF_GO))
			loongarch_idle_wait();
		membar_consumer();
	}
	intr_disable();
	splhigh();
	KASSERT(ci->ci_schedstate.spc_idleproc != NULL);
	cpu_startclock();
	csr_write(LA_CSR_EUEN, 0);
	atomic_setbits_int(&ci->ci_flags, CPUF_RUNNING);
	membar_producer();
	spllower(IPL_NONE);
	intr_enable();
	sched_toidle();
}

void
cpu_boot_secondary_processors(void)
{
	struct cpu_info *ci;
	CPU_INFO_ITERATOR cii;

	CPU_INFO_FOREACH(cii, ci) {
		if (CPU_IS_PRIMARY(ci))
			continue;
		KASSERT(ci->ci_flags & CPUF_PRESENT);
		ci->ci_randseed = (arc4random() & 0x7fffffff) + 1;
		atomic_setbits_int(&ci->ci_flags, CPUF_GO);
		membar_producer();
		loongarch_cpu_wake(ci);
		while (!(ci->ci_flags & CPUF_RUNNING)) {
			loongarch_tlb_service();
			CPU_BUSY_CYCLE();
		}
		membar_consumer();
	}
}
#endif
