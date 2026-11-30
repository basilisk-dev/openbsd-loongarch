/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <sys/device.h>
#include <uvm/uvm_extern.h>
#include <machine/mainbus.h>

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

static void
cpu_attach(struct device *parent, struct device *self, void *aux)
{
	struct cpu_info *ci = &cpu_info_primary;

	KASSERT(curcpu() == ci);
	ci->ci_dev = self;
	snprintf(cpu_model, sizeof(cpu_model), "LoongArch64 processor 0x%08x",
	    cpucfg(0));
	printf(": %s\n", cpu_model);
}
