/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <sys/device.h>
#include <uvm/uvm_extern.h>
#include <machine/mainbus.h>
#include <machine/ipi.h>
#include <machine/pmap_lock.h>
#include <machine/tlb.h>

#ifdef MULTIPROCESSOR
#error "CPU attachment currently supports only the boot CPU"
#endif

struct cpu_info cpu_info_primary = {
	.ci_self = &cpu_info_primary,
	.ci_curproc = &proc0,
	.ci_curpm = &kernel_pmap_,
	.ci_cpl = IPL_HIGH,
};
struct cpu_info *cpu_info_list = &cpu_info_primary;
char cpu_model[64];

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
	return strcmp(ma->ma_name, "cpu") == 0 &&
	    ma->ma_cpuid == cpu_info_primary.ci_cpuid &&
	    cpu_info_primary.ci_dev == NULL;
}

/* Registered before publishing this CPU to the pmap invalidation registry.
 * Additional scheduler/FPU IPI reasons belong here when their protocols exist.
 */
static void
cpu_ipi(void *arg, unsigned int pending, struct trapframe *tf)
{
	struct cpu_info *ci = arg;

	KASSERT(ci == curcpu());
	KASSERT((pending & ~(LOONGARCH_IPI_TLB | LOONGARCH_IPI_WAKE)) == 0);
	if (pending & LOONGARCH_IPI_TLB)
		loongarch_tlb_service();
	/* WAKE only breaks IDLE; scheduler work was published by the sender. */
}

static void
cpu_attach(struct device *parent, struct device *self, void *aux)
{
	struct cpu_info *ci = &cpu_info_primary;

	KASSERT(curcpu() == ci);
	ci->ci_dev = self;
	snprintf(cpu_model, sizeof(cpu_model), "LoongArch64 processor 0x%08x",
	    cpucfg(0));
	/* CPU interrupt registration is static and safe at attachment IPL.
	 * Keep bootstrap on local flushes until this handler is installed.
	 */
	loongarch_ipi_init(LOONGARCH_IPI_TLB | LOONGARCH_IPI_WAKE, cpu_ipi, ci);
	loongarch_pmap_cpu_register();
	printf(": %s, TLB IPI ready\n", cpu_model);
}
