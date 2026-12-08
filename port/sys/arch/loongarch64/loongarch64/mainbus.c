/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/device.h>
#include <machine/mainbus.h>
#include <dev/ofw/fdt.h>
#include <machine/intc.h>
#include <machine/secondary.h>
#include <machine/acpi_boot.h>

static int mainbus_match(struct device *, void *, void *);
static void mainbus_attach(struct device *, struct device *, void *);
static int mainbus_print(void *, const char *);

const struct cfattach mainbus_ca = {
	sizeof(struct device), mainbus_match, mainbus_attach
};
struct cfdriver mainbus_cd = {NULL, "mainbus", DV_DULL};

static int
mainbus_match(struct device *parent, void *match, void *aux)
{
	return mainbus_cd.cd_ndevs == 0;
}

static int
mainbus_print(void *aux, const char *parent)
{
	struct mainbus_attach_args *ma = aux;
	if (parent)
		printf("%s at %s", ma->ma_name, parent);
	return UNCONF;
}

struct mainbus_cpu {
	void *node;
	unsigned int id;
};
static struct mainbus_cpu mainbus_cpus[LOONGARCH_MAXCPUS];
static unsigned int mainbus_ncpus;

/* CPU reg values are hardware IDs, not translated bus addresses. Unlike
 * MMIO nodes, /cpus has zero size cells, unsupported by fdt_get_reg().
 */
static void *
mainbus_cpu_discover(unsigned int bootid)
{
	void *parent, *node, *boot = NULL;
	char *data;
	uint32_t cell;
	unsigned int ac, i;
	int len;
	if (loongarch_acpi_platform) {
		int found = 0;
		for (i = 0; i < loongarch_acpi_topology.ncores; i++) {
			const struct la_acpi_core *core = &loongarch_acpi_topology.cores[i];
			if (!(core->flags & 1) || core->id == UINT32_MAX)
				continue;
			if (core->id >= 1024 || mainbus_ncpus == nitems(mainbus_cpus))
				panic("mainbus: ACPI CPU exceeds port limits");
			mainbus_cpus[mainbus_ncpus++].id = core->id;
			found |= core->id == bootid;
		}
		if (!found)
			panic("mainbus: boot CPU absent from MADT");
		return NULL;
	}
	parent = fdt_find_node("/cpus");

	if (parent == NULL)
		panic("mainbus: missing CPU topology");
	if (fdt_node_property(parent, "#address-cells", &data) != sizeof(cell))
		panic("mainbus: invalid CPU address cells");
	memcpy(&cell, data, sizeof(cell));
	ac = betoh32(cell);
	if (ac != 1 && ac != 2)
		panic("mainbus: unsupported CPU address cells");
	if (fdt_node_property(parent, "#size-cells", &data) != sizeof(cell))
		panic("mainbus: invalid CPU size cells");
	memcpy(&cell, data, sizeof(cell));
	if (betoh32(cell) != 0)
		panic("mainbus: nonzero CPU size cells");
	for (node = fdt_child_node(parent); node; node = fdt_next_node(node)) {
		uint64_t id = 0;
		if (fdt_node_property(node, "device_type", &data) != 4 ||
		    memcmp(data, "cpu", 4) != 0)
			continue;
		len = fdt_node_property(node, "status", &data);
		if (len > 0 && !((len == 3 && memcmp(data, "ok", 3) == 0) ||
		    (len == 5 && memcmp(data, "okay", 5) == 0)))
			continue;
		if (fdt_node_property(node, "reg", &data) != ac * sizeof(cell))
			panic("mainbus: invalid CPU reg");
		for (i = 0; i < ac; i++) {
			memcpy(&cell, data + i * sizeof(cell), sizeof(cell));
			id = (id << 32) | betoh32(cell);
		}
		if (id >= 1024)
			panic("mainbus: CPU ID exceeds IPI addressing");
		for (i = 0; i < mainbus_ncpus; i++)
			if (mainbus_cpus[i].id == id)
				panic("mainbus: duplicate CPU ID");
		if (mainbus_ncpus == nitems(mainbus_cpus))
			panic("mainbus: too many CPUs");
		mainbus_cpus[mainbus_ncpus++] = (struct mainbus_cpu){node, id};
		if (id == bootid)
			boot = node;
	}
	if (boot == NULL)
		panic("mainbus: boot CPU missing from topology");
	return boot;
}

static void
mainbus_attach(struct device *parent, struct device *self, void *aux)
{
	struct mainbus_attach_args ma = {
		.ma_name = "cpu",
		.ma_iot = &loongarch64_bs_tag,
		.ma_dmat = &loongarch64_dma_tag,
	};

	struct fdt_reg picreg = {0}, eioreg = {0};
	void *node;

	printf(": %s\n", loongarch_acpi_platform ? "ACPI" : "QEMU virt");
	ma.ma_name = "efifb";
	config_found(self, &ma, mainbus_print);
	ma.ma_name = "cpu";
	/* The boot CPU is already executing. */
	ma.ma_cpuid = curcpu()->ci_hwid;
	ma.ma_node = mainbus_cpu_discover(ma.ma_cpuid);
#ifdef MULTIPROCESSOR
	/* MI allocates per-CPU counter arrays after autoconfiguration using
	 * this count, independently of the number of running CPUs. */
	ncpusfound = mainbus_ncpus;
#endif
	printf("CPU topology: %u enabled, boot ID %u, 1 active\n",
	    mainbus_ncpus, ma.ma_cpuid);
	if (config_found(self, &ma, mainbus_print) == NULL)
		panic("mainbus: primary CPU did not attach");
#ifdef MULTIPROCESSOR
	for (unsigned int i = 0; i < mainbus_ncpus; i++) {
		if (mainbus_cpus[i].id == curcpu()->ci_hwid)
			continue;
		ma.ma_cpuid = mainbus_cpus[i].id;
		ma.ma_node = mainbus_cpus[i].node;
		if (config_found(self, &ma, mainbus_print) == NULL)
			panic("mainbus: secondary CPU did not attach");
	}
#elif defined(LOONGARCH_AP_HATCH)
	/* Test actual kernel entry and remote invalidations before SMP scheduling. */
	for (unsigned int i = 0; i < mainbus_ncpus; i++)
		if (mainbus_cpus[i].id != ma.ma_cpuid)
			loongarch_secondary_boot(mainbus_cpus[i].id);
#endif
	if (loongarch_acpi_platform) {
		loongarch_intc_init_acpi(&loongarch_acpi_topology);
		ma.ma_name = "acpi";
		ma.ma_node = NULL;
		if (config_found(self, &ma, mainbus_print) == NULL)
			panic("mainbus: ACPI did not attach");
		return;
	}
	for (node = fdt_child_node(fdt_find_node("/")); node; node = fdt_next_node(node)) {
		if (fdt_is_compatible(node, "loongson,pch-pic-1.0"))
			(void)fdt_get_reg(node, 0, &picreg);
		if (fdt_is_compatible(node, "loongson,ls2k2000-eiointc"))
			(void)fdt_get_reg(node, 0, &eioreg);
	}
	if (picreg.size < 0x400 || eioreg.addr != 0x1400)
		panic("mainbus: unsupported external interrupt controllers");
	loongarch_intc_init(picreg.addr, eioreg.addr);
	printf("external interrupts: PCH PIC and EIOINTC, CPU0\n");
	ma.ma_name = "com";
	for (ma.ma_node = fdt_child_node(fdt_find_node("/")); ma.ma_node;
	    ma.ma_node = fdt_next_node(ma.ma_node))
		if (fdt_is_compatible(ma.ma_node, "ns16550a"))
			config_found(self, &ma, mainbus_print);
	/* QEMU virt does not describe the fixed LS7A RTC in its FDT. */
	ma.ma_name = "lsrtc";
	ma.ma_node = NULL;
	config_found(self, &ma, mainbus_print);
	ma.ma_name = "pcie";
	for (ma.ma_node = fdt_child_node(fdt_find_node("/")); ma.ma_node;
	    ma.ma_node = fdt_next_node(ma.ma_node))
		if (fdt_is_compatible(ma.ma_node, "pci-host-ecam-generic"))
			config_found(self, &ma, mainbus_print);
}
