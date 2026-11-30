/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/device.h>
#include <machine/mainbus.h>
#include <dev/ofw/fdt.h>
#include <machine/intc.h>

#ifdef MULTIPROCESSOR
#error "Mainbus CPU discovery and secondary startup are not implemented"
#endif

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

	printf(": QEMU virt\n");
	/* The boot CPU is already executing. */
	ma.ma_cpuid = curcpu()->ci_cpuid;
	if (config_found(self, &ma, mainbus_print) == NULL)
		panic("mainbus: primary CPU did not attach");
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
