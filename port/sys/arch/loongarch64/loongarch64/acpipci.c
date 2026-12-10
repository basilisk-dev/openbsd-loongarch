/*	$OpenBSD: acpipci.c,v 1.44 2026/01/06 11:51:33 patrick Exp $	*/
/*
 * Copyright (c) 2018 Mark Kettenis
 *
 * Permission to use, copy, modify, and distribute this software for any
 * purpose with or without fee is hereby granted, provided that the above
 * copyright notice and this permission notice appear in all copies.
 *
 * THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
 * WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
 * MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
 * ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
 * WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
 * ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
 * OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
 */

#include <sys/param.h>
#include <sys/device.h>
#include <sys/extent.h>
#include <sys/malloc.h>
#include <sys/mutex.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>

#include <machine/bus.h>

#include <dev/acpi/acpireg.h>
#include <dev/acpi/acpivar.h>
#include <dev/acpi/acpidev.h>
#include <dev/acpi/amltypes.h>
#include <dev/acpi/dsdt.h>

#include <dev/pci/pcidevs.h>
#include <dev/pci/pcireg.h>
#include <dev/pci/pcivar.h>
#include <dev/pci/ppbreg.h>

#include <machine/acpi_boot.h>
#include <machine/intc.h>
#include <machine/vmparam.h>

struct acpipci_mcfg {
	SLIST_ENTRY(acpipci_mcfg) am_list;

	uint16_t	am_segment;
	uint8_t		am_min_bus;
	uint8_t		am_max_bus;
	int am_loongson;
	bus_addr_t am_base;

	bus_space_tag_t	am_iot;
	bus_space_handle_t am_ioh;

	struct machine_pci_chipset am_pc;
};

struct acpipci_trans {
	struct acpipci_trans *at_next;
	bus_space_tag_t	at_iot;
	bus_addr_t	at_base;
	bus_size_t	at_size;
	bus_size_t	at_offset;
};

struct acpipci_softc {
	struct device	sc_dev;
	struct acpi_softc *sc_acpi;
	struct aml_node *sc_node;
	bus_space_tag_t	sc_iot;
	pci_chipset_tag_t sc_pc;
	struct machine_pci_chipset sc_chipset;

	struct bus_space sc_bus_iot;
	struct bus_space sc_bus_memt;
	struct acpipci_trans *sc_io_trans;
	struct acpipci_trans *sc_mem_trans;

	struct extent	*sc_busex;
	struct extent	*sc_memex;
	struct extent	*sc_ioex;
	char		sc_busex_name[32];
	char		sc_ioex_name[32];
	char		sc_memex_name[32];
	int		sc_bus;
	uint32_t	sc_seg;

	bus_addr_t sc_mem_prefix;
	int sc_msi;
	struct mutex sc_msi_lock;
	SLIST_HEAD(, acpipci_intr_handle) sc_msi_handlers;
};

struct acpipci_intr_handle {
	SLIST_ENTRY(acpipci_intr_handle) link;
	pci_intr_handle_t ih;
	void *handler;
	unsigned int vector;
};

int	acpipci_match(struct device *, void *, void *);
void	acpipci_attach(struct device *, struct device *, void *);
extern struct machine_pci_chipset acpipci_dummy_chipset;

const struct cfattach acpipci_ca = {
	sizeof(struct acpipci_softc), acpipci_match, acpipci_attach
};

struct cfdriver acpipci_cd = {
	NULL, "acpipci", DV_DULL
};

const char *acpipci_hids[] = {
	"PNP0A08",
	NULL
};

int	acpipci_parse_resources(int, union acpi_resource *, void *);
int	acpipci_bs_map(bus_space_tag_t, bus_addr_t, bus_size_t, int,
	    bus_space_handle_t *);
paddr_t acpipci_bs_mmap(bus_space_tag_t, bus_addr_t, off_t, int, int);

void	acpipci_attach_hook(struct device *, struct device *,
	    struct pcibus_attach_args *);
int	acpipci_bus_maxdevs(void *, int);
pcitag_t acpipci_make_tag(void *, int, int, int);
void	acpipci_decompose_tag(void *, pcitag_t, int *, int *, int *);
int	acpipci_conf_size(void *, pcitag_t);
pcireg_t acpipci_conf_read(void *, pcitag_t, int);
void	acpipci_conf_write(void *, pcitag_t, int, pcireg_t);
int	acpipci_probe_device_hook(void *, struct pci_attach_args *);

int	acpipci_intr_map(struct pci_attach_args *, pci_intr_handle_t *);
const char *acpipci_intr_string(void *, pci_intr_handle_t);
void	*acpipci_intr_establish(void *, pci_intr_handle_t, int,
	    struct cpu_info *, int (*)(void *), void *, char *);
void	acpipci_intr_disestablish(void *, void *);


int
acpipci_match(struct device *parent, void *match, void *aux)
{
	struct acpi_attach_args *aaa = aux;
	struct cfdata *cf = match;

	return acpi_matchhids(aaa, acpipci_hids, cf->cf_driver->cd_name);
}

void
acpipci_attach(struct device *parent, struct device *self, void *aux)
{
	struct acpi_attach_args *aaa = aux;
	struct acpipci_softc *sc = (struct acpipci_softc *)self;
	struct pcibus_attach_args pba;
	struct aml_value res;
	uint64_t bbn = 0;
	uint64_t seg = 0, pcih = 0;
	struct acpipci_mcfg *am;

	sc->sc_acpi = (struct acpi_softc *)parent;
	sc->sc_node = aaa->aaa_node;
	if (!(aaa->aaa_dmat->_flags & BUS_DMA_COHERENT)) {
		printf(": noncoherent DMA is not supported\n");
		return;
	}
	printf(" %s", sc->sc_node->name);

	if (aml_evalname(sc->sc_acpi, sc->sc_node, "_CRS", 0, NULL, &res)) {
		printf(": can't find resources\n");
		return;
	}

	aml_evalinteger(sc->sc_acpi, sc->sc_node, "_BBN", 0, NULL, &bbn);
	sc->sc_bus = bbn;

	aml_evalinteger(sc->sc_acpi, sc->sc_node, "_SEG", 0, NULL, &seg);
	if (bbn > 255 || seg > 65535) {
		printf(": invalid bus or segment\n");
		aml_freevalue(&res);
		return;
	}
	sc->sc_seg = seg;
	sc->sc_pc = pci_lookup_segment(sc->sc_seg, sc->sc_bus);
	if (sc->sc_pc == &acpipci_dummy_chipset) {
		printf(": no mapped configuration window\n");
		aml_freevalue(&res);
		return;
	}
	/* Several root buses may share one MCFG window, but each has its
	 * own resource translations and interrupt routing namespace. */
	am = sc->sc_pc->pc_conf_v;
	/* Legacy Loongson _CRS includes the host routing prefix, while
	 * device BARs do not. PCIH opts into firmware's explicit layout. */
	aml_evalinteger(sc->sc_acpi, sc->sc_node, "PCIH", 0, NULL, &pcih);
	if (am->am_loongson && pcih == 0)
		sc->sc_mem_prefix = am->am_base & ~((1UL << 40) - 1);
	sc->sc_chipset = *sc->sc_pc;
	sc->sc_pc = &sc->sc_chipset;

	sc->sc_iot = aaa->aaa_memt;

	printf("\n");

	/* Create extents for our address spaces. */
	snprintf(sc->sc_busex_name, sizeof(sc->sc_busex_name),
	    "%s pcibus", sc->sc_dev.dv_xname);
	snprintf(sc->sc_ioex_name, sizeof(sc->sc_ioex_name),
	    "%s pciio", sc->sc_dev.dv_xname);
	snprintf(sc->sc_memex_name, sizeof(sc->sc_memex_name),
	    "%s pcimem", sc->sc_dev.dv_xname);
	sc->sc_busex = extent_create(sc->sc_busex_name, 0, 255,
	    M_DEVBUF, NULL, 0, EX_WAITOK | EX_FILLED);
	sc->sc_ioex = extent_create(sc->sc_ioex_name, 0, 0xffffffff,
	    M_DEVBUF, NULL, 0, EX_WAITOK | EX_FILLED);
	sc->sc_memex = extent_create(sc->sc_memex_name, 0, (u_long)-1,
	    M_DEVBUF, NULL, 0, EX_WAITOK | EX_FILLED);

	aml_parse_resource(&res, acpipci_parse_resources, sc);
	aml_freevalue(&res);

	memcpy(&sc->sc_bus_iot, sc->sc_iot, sizeof(sc->sc_bus_iot));
	sc->sc_bus_iot.bus_private = sc->sc_io_trans;
	sc->sc_bus_iot._space_map = acpipci_bs_map;
	sc->sc_bus_iot._space_mmap = acpipci_bs_mmap;
	memcpy(&sc->sc_bus_memt, sc->sc_iot, sizeof(sc->sc_bus_memt));
	sc->sc_bus_memt.bus_private = sc->sc_mem_trans;
	sc->sc_bus_memt._space_map = acpipci_bs_map;
	sc->sc_bus_memt._space_mmap = acpipci_bs_mmap;

	sc->sc_msi = loongarch_msi_address != 0;
	mtx_init(&sc->sc_msi_lock, IPL_HIGH);
	SLIST_INIT(&sc->sc_msi_handlers);

	KASSERT(sc->sc_pc->pc_intr_v == NULL);

	sc->sc_pc->pc_probe_device_hook = acpipci_probe_device_hook;

	sc->sc_pc->pc_intr_v = sc;
	sc->sc_pc->pc_intr_map = acpipci_intr_map;
	sc->sc_pc->pc_intr_map_msi = _pci_intr_map_msi;
	sc->sc_pc->pc_intr_map_msivec = _pci_intr_map_msivec;
	sc->sc_pc->pc_intr_map_msix = _pci_intr_map_msix;
	sc->sc_pc->pc_intr_string = acpipci_intr_string;
	sc->sc_pc->pc_intr_establish = acpipci_intr_establish;
	sc->sc_pc->pc_intr_disestablish = acpipci_intr_disestablish;

	memset(&pba, 0, sizeof(pba));
	pba.pba_busname = "pci";
	pba.pba_iot = &sc->sc_bus_iot;
	pba.pba_memt = &sc->sc_bus_memt;
	pba.pba_dmat = aaa->aaa_dmat;
	pba.pba_pc = sc->sc_pc;
	pba.pba_busex = sc->sc_busex;
	pba.pba_ioex = sc->sc_ioex;
	pba.pba_memex = sc->sc_memex;
	pba.pba_pmemex = sc->sc_memex;
	pba.pba_domain = pci_ndomains++;
	pba.pba_bus = sc->sc_bus;
	pba.pba_flags = PCI_FLAGS_IO_ENABLED | PCI_FLAGS_MEM_ENABLED;
	if (sc->sc_msi) {
		pba.pba_flags |= PCI_FLAGS_MSI_ENABLED;
	}

	config_found(self, &pba, NULL);
}

/* Convert a legacy Loongson CPU window to PCI bus coordinates. */
static int
acpipci_mem_window(u_long prefix, u_long *min, u_long len, u_long *tra)
{
	u_long physical;
	if (!prefix)
		return 0;
	/* Explicit translations already describe the bus-to-host mapping. */
	if (*tra)
		return 0;
	physical = *min | prefix;
	*min = physical - prefix;
	*tra = prefix;
	if (len == 0 || *min > ULONG_MAX - (len - 1) ||
	    physical > ULONG_MAX - (len - 1) ||
	    ((*min + len - 1) & prefix))
		return EINVAL;
	return 0;
}

int
acpipci_parse_resources(int crsidx, union acpi_resource *crs, void *arg)
{
	struct acpipci_softc *sc = arg;
	struct acpipci_trans *at;
	int type = AML_CRSTYPE(crs);
	int restype, tflags;
	u_long min, len = 0, tra;

	switch (type) {
	case LR_WORD:
		restype = crs->lr_word.type;
		tflags = crs->lr_word.tflags;
		min = crs->lr_word._min;
		len = crs->lr_word._len;
		tra = crs->lr_word._tra;
		break;
	case LR_DWORD:
		restype = crs->lr_dword.type;
		tflags = crs->lr_dword.tflags;
		min = crs->lr_dword._min;
		len = crs->lr_dword._len;
		tra = crs->lr_dword._tra;
		break;
	case LR_QWORD:
		restype = crs->lr_qword.type;
		tflags = crs->lr_qword.tflags;
		min = crs->lr_qword._min;
		len = crs->lr_qword._len;
		tra = crs->lr_qword._tra;
		break;
	case LR_MEM32FIXED:
		restype = LR_TYPE_MEMORY;
		tflags = 0;
		min = crs->lr_m32fixed._bas;
		len = crs->lr_m32fixed._len;
		tra = 0;
		break;
	}

	if (len == 0)
		return 0;
	if (min > ULONG_MAX - (len - 1) || tra > ULONG_MAX - min ||
	    len - 1 > ULONG_MAX - min - tra)
		panic("acpipci: overflowing firmware resource");

	switch (restype) {
	case LR_TYPE_MEMORY:
		if (tflags & LR_MEMORY_TTP)
			return 0;
		if (acpipci_mem_window(sc->sc_mem_prefix, &min, len, &tra))
			panic("acpipci: invalid legacy memory window");
		printf("%s: PCI memory 0x%lx/0x%lx -> host 0x%lx\n",
		    sc->sc_dev.dv_xname, min, len, min + tra);
		extent_free(sc->sc_memex, min, len, EX_WAITOK);
		at = malloc(sizeof(struct acpipci_trans), M_DEVBUF, M_WAITOK);
		at->at_iot = sc->sc_iot;
		at->at_base = min;
		at->at_size = len;
		at->at_offset = tra;
		at->at_next = sc->sc_mem_trans;
		sc->sc_mem_trans = at;
		break;
	case LR_TYPE_IO:
		/*
		 * Don't check _TTP as various firmwares don't set it,
		 * even though they should!!
		 */
		extent_free(sc->sc_ioex, min, len, EX_WAITOK);
		at = malloc(sizeof(struct acpipci_trans), M_DEVBUF, M_WAITOK);
		at->at_iot = sc->sc_iot;
		at->at_base = min;
		at->at_size = len;
		at->at_offset = tra;
		at->at_next = sc->sc_io_trans;
		sc->sc_io_trans = at;
		break;
	case LR_TYPE_BUS:
		extent_free(sc->sc_busex, min, len, EX_WAITOK);
		/*
		 * Let _CRS minimum bus number override _BBN.
		 */
		sc->sc_bus = min;
		break;
	}

	return 0;
}

void
acpipci_attach_hook(struct device *parent, struct device *self,
    struct pcibus_attach_args *pba)
{
}

int
acpipci_bus_maxdevs(void *v, int bus)
{
	return 32;
}

pcitag_t
acpipci_make_tag(void *v, int bus, int device, int function)
{
	return ((bus << 20) | (device << 15) | (function << 12));
}

void
acpipci_decompose_tag(void *v, pcitag_t tag, int *bp, int *dp, int *fp)
{
	if (bp != NULL)
		*bp = (tag >> 20) & 0xff;
	if (dp != NULL)
		*dp = (tag >> 15) & 0x1f;
	if (fp != NULL)
		*fp = (tag >> 12) & 0x7;
}

int
acpipci_conf_size(void *v, pcitag_t tag)
{
	return PCIE_CONFIG_SPACE_SIZE;
}

/* Translate a BDF tag into the firmware-selected configuration layout. */
static int
acpipci_conf_offset(struct acpipci_mcfg *am, pcitag_t tag, int reg,
    bus_size_t *offset)
{
	if (tag < (am->am_min_bus << 20) ||
	    tag >= ((am->am_max_bus + 1) << 20) || (tag & 0xfff) ||
	    reg < 0 || reg >= PCIE_CONFIG_SPACE_SIZE || (reg & 3))
		return EINVAL;
	if (am->am_loongson) {
		unsigned int bus = (tag >> 20) & 255, dev = (tag >> 15) & 31;
		unsigned int function = (tag >> 12) & 7;
		/* Unimplemented functions on the integrated bridge alias function 0. */
		if (bus == am->am_min_bus && dev >= 9 && dev <= 20 && function)
			return ENXIO;
		tag = (dev << 11) | (function << 8) | (reg & 255) |
		    ((reg & 0xf00) << 16);
		if (bus != am->am_min_bus)
			tag |= (1U << 28) | (bus << 16);
		reg = 0;
	}
	*offset = tag | reg;
	return 0;
}

pcireg_t
acpipci_conf_read(void *v, pcitag_t tag, int reg)
{
	struct acpipci_mcfg *am = v;
	bus_size_t offset;
	if (acpipci_conf_offset(am, tag, reg, &offset))
		return 0xffffffff;
	return bus_space_read_4(am->am_iot, am->am_ioh, offset);
}

void
acpipci_conf_write(void *v, pcitag_t tag, int reg, pcireg_t data)
{
	struct acpipci_mcfg *am = v;
	bus_size_t offset;
	if (acpipci_conf_offset(am, tag, reg, &offset))
		return;
	bus_space_write_4(am->am_iot, am->am_ioh, offset, data);
}

int
acpipci_probe_device_hook(void *v, struct pci_attach_args *pa)
{
	return 0;
}

int
acpipci_intr_swizzle(struct pci_attach_args *pa, pci_intr_handle_t *ihp)
{
	int dev, swizpin;
	pcireg_t id;

	if (pa->pa_bridgeih == NULL)
		return -1;

	pci_decompose_tag(pa->pa_pc, pa->pa_tag, NULL, &dev, NULL);
	swizpin = PPB_INTERRUPT_SWIZZLE(pa->pa_rawintrpin, dev);

	/*
	 * Qualcomm SC8280XP Root Complex violates PCI bridge
	 * interrupt swizzling rules.
	 */
	if (pa->pa_bridgetag) {
		id = pci_conf_read(pa->pa_pc, *pa->pa_bridgetag, PCI_ID_REG);
		if (PCI_VENDOR(id) == PCI_VENDOR_QUALCOMM &&
		    PCI_PRODUCT(id) == PCI_PRODUCT_QUALCOMM_SC8280XP_PCIE) {
			swizpin = (((swizpin - 1) + 3) % 4) + 1;
		}
	}

	if (pa->pa_bridgeih[swizpin - 1].ih_type == PCI_NONE)
		return -1;

	*ihp = pa->pa_bridgeih[swizpin - 1];
	return 0;
}

struct acpipci_link_irq {
	unsigned int index;
	int irq;
	int flags;
};

static int
acpipci_getirq(int crsidx, union acpi_resource *crs, void *arg)
{
	struct acpipci_link_irq *link = arg;
	unsigned int mask, flags;
	if (crsidx < 0 || (unsigned int)crsidx != link->index)
		return 0;
	switch (AML_CRSTYPE(crs)) {
	case SR_IRQ:
		mask = letoh16(crs->sr_irq.irq_mask);
		if (!mask || (mask & (mask - 1)))
			break;
		link->irq = ffs(mask) - 1;
		/* The short descriptor defaults to edge/high/exclusive. */
		flags = AML_CRSLEN(crs) == 3 ? SR_IRQ_MODE : crs->sr_irq.irq_flags;
		link->flags = (flags & SR_IRQ_MODE ? LR_EXTIRQ_MODE : 0) |
		    (flags & SR_IRQ_POLARITY ? LR_EXTIRQ_POLARITY : 0);
		break;
	case LR_EXTIRQ:
		if (crs->lr_extirq.irq_count != 1 ||
		    letoh32(crs->lr_extirq.irq[0]) > INT_MAX)
			break;
		link->irq = letoh32(crs->lr_extirq.irq[0]);
		link->flags = crs->lr_extirq.flags;
		break;
	}
	return 0;
}

static int
acpipci_intr_link(struct acpipci_softc *sc, struct aml_node *node,
    struct aml_value *val, unsigned int index, int *flags)
{
	struct aml_value res;
	struct acpipci_link_irq link = { .index = index, .irq = -1 };
	int64_t sta;

	if (val->type == AML_OBJTYPE_NAMEREF) {
		node = aml_searchrel(node, aml_getname(val->v_nameref));
		if (node == NULL || node->value == NULL)
			return -1;
		val = node->value;
	}
	if (val->type == AML_OBJTYPE_OBJREF)
		val = val->v_objref.ref;
	if (val == NULL || val->type != AML_OBJTYPE_DEVICE)
		return -1;

	sta = acpi_getsta(sc->sc_acpi, val->node);
	if ((sta & (STA_PRESENT | STA_ENABLED)) != (STA_PRESENT | STA_ENABLED))
		return -1;
	if (aml_evalname(sc->sc_acpi, val->node, "_CRS", 0, NULL, &res))
		return -1;
	aml_parse_resource(&res, acpipci_getirq, &link);
	aml_freevalue(&res);
	*flags = link.flags;
	return link.irq;
}

int
acpipci_intr_map(struct pci_attach_args *pa, pci_intr_handle_t *ihp)
{
	struct acpipci_softc *sc = pa->pa_pc->pc_intr_v;
	struct aml_node *node = sc->sc_node;
	struct aml_value res;
	uint64_t addr, pin, source, index;
	int i, flags;

	if (pa->pa_intrpin < 1 || pa->pa_intrpin > 4)
		return -1;

	/*
	 * If we're behind a bridge, we need to look for a _PRT for
	 * it.  If we don't find a _PRT, we need to swizzle.  If we're
	 * not behind a bridge we need to look for a _PRT on the host
	 * bridge node itself.
	 */
	if (pa->pa_bridgetag) {
		node = acpi_find_pci(pa->pa_pc, *pa->pa_bridgetag);
		if (node == NULL)
			return acpipci_intr_swizzle(pa, ihp);
	}

	if (aml_evalname(sc->sc_acpi, node, "_PRT", 0, NULL, &res))
		return acpipci_intr_swizzle(pa, ihp);

	if (res.type != AML_OBJTYPE_PACKAGE) {
		aml_freevalue(&res);
		return -1;
	}

	for (i = 0; i < res.length; i++) {
		struct aml_value *val = res.v_package[i];

		if (val->type != AML_OBJTYPE_PACKAGE)
			continue;
		if (val->length != 4)
			continue;
		if (val->v_package[0]->type != AML_OBJTYPE_INTEGER ||
		    val->v_package[1]->type != AML_OBJTYPE_INTEGER ||
		    val->v_package[3]->type != AML_OBJTYPE_INTEGER)
			continue;

		addr = val->v_package[0]->v_integer;
		pin = val->v_package[1]->v_integer;
		if (ACPI_ADR_PCIDEV(addr) != pa->pa_device ||
		    ACPI_ADR_PCIFUN(addr) != 0xffff ||
		    pin != pa->pa_intrpin - 1)
			continue;

		/* LPIC receives PCI INTx as level/high. Link resources below
		 * supply their own trigger and polarity flags. */
		flags = 0;
		index = val->v_package[3]->v_integer;
		if (index > INT_MAX)
			continue;
		if (val->v_package[2]->type == AML_OBJTYPE_INTEGER) {
			source = val->v_package[2]->v_integer;
			index = val->v_package[3]->v_integer;
		} else {
			source = 0;
			index = acpipci_intr_link(sc, node, val->v_package[2], index, &flags);
		}
		if (source != 0 || index == -1)
			continue;

		ihp->ih_pc = pa->pa_pc;
		ihp->ih_tag = pa->pa_tag;
		ihp->ih_intrpin = index;
		ihp->ih_intrflags = flags;
		ihp->ih_type = PCI_INTX;
		ihp->ih_dmat = pa->pa_dmat;

		aml_freevalue(&res);
		return 0;
	}

	aml_freevalue(&res);
	return -1;
}

const char *
acpipci_intr_string(void *v, pci_intr_handle_t ih)
{
	static char irqstr[32];

	switch (ih.ih_type) {
	case PCI_MSI:
		return "msi";
	case PCI_MSIX:
		return "msix";
	}

	snprintf(irqstr, sizeof(irqstr), "irq %d", ih.ih_intrpin);
	return irqstr;
}

/* Reserve device entries before programming them. MSI and MSI-X must not
 * own the same function simultaneously, nor may two handlers own one entry. */
static int
acpipci_msi_reserve(struct acpipci_softc *sc, struct acpipci_intr_handle *cookie)
{
	struct acpipci_intr_handle *p;
	mtx_enter(&sc->sc_msi_lock);
	SLIST_FOREACH(p, &sc->sc_msi_handlers, link) {
		if (p->ih.ih_tag == cookie->ih.ih_tag &&
		    (p->ih.ih_type != cookie->ih.ih_type ||
		    cookie->ih.ih_type == PCI_MSI ||
		    p->ih.ih_intrpin == cookie->ih.ih_intrpin)) {
			mtx_leave(&sc->sc_msi_lock);
			return 0;
		}
	}
	SLIST_INSERT_HEAD(&sc->sc_msi_handlers, cookie, link);
	mtx_leave(&sc->sc_msi_lock);
	return 1;
}

static void
acpipci_msi_release(struct acpipci_softc *sc, struct acpipci_intr_handle *cookie)
{
	mtx_enter(&sc->sc_msi_lock);
	SLIST_REMOVE(&sc->sc_msi_handlers, cookie, acpipci_intr_handle, link);
	mtx_leave(&sc->sc_msi_lock);
}

void *
acpipci_intr_establish(void *v, pci_intr_handle_t ih, int level,
    struct cpu_info *ci, int (*func)(void *), void *arg, char *name)
{
	struct acpipci_softc *sc = v;
	struct acpipci_intr_handle *cookie;
	if ((ci && !CPU_IS_PRIMARY(ci)) ||
	    (ih.ih_type != PCI_INTX && ih.ih_type != PCI_MSI && ih.ih_type != PCI_MSIX))
		return NULL;
	cookie = malloc(sizeof(*cookie), M_DEVBUF, M_NOWAIT | M_ZERO);
	if (!cookie)
		return NULL;
	cookie->ih = ih;
	if (ih.ih_type != PCI_INTX &&
	    (!sc->sc_msi || !acpipci_msi_reserve(sc, cookie))) {
		free(cookie, M_DEVBUF, sizeof(*cookie));
		return NULL;
	}
	if (ih.ih_type == PCI_INTX)
		cookie->handler = acpi_intr_establish(ih.ih_intrpin,
		    ih.ih_intrflags, level, func, arg, name);
	else if (sc->sc_msi)
		cookie->handler = loongarch_intc_msi_establish(level, func, arg,
		    &cookie->vector);
	if (!cookie->handler) {
		if (ih.ih_type != PCI_INTX)
			acpipci_msi_release(sc, cookie);
		free(cookie, M_DEVBUF, sizeof(*cookie));
		return NULL;
	}
	if (ih.ih_type == PCI_MSIX)
		pci_msix_enable(ih.ih_pc, ih.ih_tag, &sc->sc_bus_memt,
		    ih.ih_intrpin, loongarch_msi_address, cookie->vector);
	else if (ih.ih_type == PCI_MSI)
		pci_msi_enable(ih.ih_pc, ih.ih_tag, loongarch_msi_address,
		    cookie->vector);
	return cookie;
}

void
acpipci_intr_disestablish(void *v, void *arg)
{
	struct acpipci_softc *sc = v;
	struct acpipci_intr_handle *cookie = arg;
	pci_intr_handle_t ih = cookie->ih;
	pcireg_t reg;
	int off;
	if (ih.ih_type == PCI_MSI) {
		if (pci_get_capability(ih.ih_pc, ih.ih_tag, PCI_CAP_MSI, &off, &reg))
			pci_conf_write(ih.ih_pc, ih.ih_tag, off, reg & ~PCI_MSI_MC_MSIE);
	} else if (ih.ih_type == PCI_MSIX) {
		bus_space_handle_t table;
		if (pci_msix_table_map(ih.ih_pc, ih.ih_tag, &sc->sc_bus_memt, &table) == 0) {
			reg = bus_space_read_4(&sc->sc_bus_memt, table, PCI_MSIX_VC(ih.ih_intrpin));
			bus_space_write_4(&sc->sc_bus_memt, table, PCI_MSIX_VC(ih.ih_intrpin),
			    reg | PCI_MSIX_VC_MASK);
			bus_space_barrier(&sc->sc_bus_memt, table, PCI_MSIX_VC(ih.ih_intrpin), 4,
			    BUS_SPACE_BARRIER_WRITE);
			pci_msix_table_unmap(ih.ih_pc, ih.ih_tag, &sc->sc_bus_memt, table);
		}
	}
	loongarch_intc_disestablish(cookie->handler);
	if (ih.ih_type != PCI_INTX)
		acpipci_msi_release(sc, cookie);
	free(cookie, M_DEVBUF, sizeof(*cookie));
}

/*
 * Translate memory address if needed.
 */
int
acpipci_bs_map(bus_space_tag_t t, bus_addr_t addr, bus_size_t size,
    int flags, bus_space_handle_t *bshp)
{
	struct acpipci_trans *at;

	for (at = t->bus_private; at; at = at->at_next) {
		if (addr >= at->at_base && addr - at->at_base < at->at_size &&
		    size <= at->at_size - (addr - at->at_base)) {
			return bus_space_map(at->at_iot,
			    addr + at->at_offset, size, flags, bshp);
		}
	}

	return ENXIO;
}

paddr_t
acpipci_bs_mmap(bus_space_tag_t t, bus_addr_t addr, off_t off,
    int prot, int flags)
{
	struct acpipci_trans *at;

	for (at = t->bus_private; at; at = at->at_next) {
		if (off >= 0 && addr >= at->at_base &&
		    addr - at->at_base < at->at_size &&
		    (uint64_t)off < at->at_size - (addr - at->at_base) &&
		    PAGE_SIZE <= at->at_size - (addr - at->at_base) - off) {
			return bus_space_mmap(at->at_iot,
			    addr + at->at_offset, off, prot, flags);
		}
	}

	return -1;
}

SLIST_HEAD(,acpipci_mcfg) acpipci_mcfgs =
    SLIST_HEAD_INITIALIZER(acpipci_mcfgs);

void
pci_mcfg_init(bus_space_tag_t iot, bus_addr_t addr, int segment,
    int min_bus, int max_bus)
{
	struct acpipci_mcfg *am;
	const uint8_t *header = (void *)PHYS_TO_DMAP(loongarch_acpi_tables.mcfg.address);

	am = malloc(sizeof(struct acpipci_mcfg), M_DEVBUF, M_WAITOK | M_ZERO);
	am->am_base = addr;
	am->am_segment = segment;
	am->am_min_bus = min_bus;
	am->am_max_bus = max_bus;

	/* Loongson firmware's MCFG identifies its non-ECAM CFG1 layout.
	 * Base and segment/bus ranges still come exclusively from firmware. */
	am->am_loongson = !memcmp(header + 10, "LOONGS", 6) &&
	    !memcmp(header + 16, "LOONGSON", 8);
	am->am_iot = iot;
	if (bus_space_map(iot, addr, am->am_loongson ? (1UL << 29) : (max_bus + 1UL) << 20, 0, &am->am_ioh))
		panic("%s: can't map config space", __func__);

	am->am_pc.pc_conf_v = am;
	am->am_pc.pc_attach_hook = acpipci_attach_hook;
	am->am_pc.pc_bus_maxdevs = acpipci_bus_maxdevs;
	am->am_pc.pc_make_tag = acpipci_make_tag;
	am->am_pc.pc_decompose_tag = acpipci_decompose_tag;
	am->am_pc.pc_conf_size = acpipci_conf_size;
	am->am_pc.pc_conf_read = acpipci_conf_read;
	am->am_pc.pc_conf_write = acpipci_conf_write;
	SLIST_INSERT_HEAD(&acpipci_mcfgs, am, am_list);
}

pcireg_t
acpipci_dummy_conf_read(void *v, pcitag_t tag, int reg)
{
	return 0xffffffff;
}

void
acpipci_dummy_conf_write(void *v, pcitag_t tag, int reg, pcireg_t data)
{
}

struct machine_pci_chipset acpipci_dummy_chipset = {
	.pc_attach_hook = acpipci_attach_hook,
	.pc_bus_maxdevs = acpipci_bus_maxdevs,
	.pc_make_tag = acpipci_make_tag,
	.pc_decompose_tag = acpipci_decompose_tag,
	.pc_conf_size = acpipci_conf_size,
	.pc_conf_read = acpipci_dummy_conf_read,
	.pc_conf_write = acpipci_dummy_conf_write,
};

pci_chipset_tag_t
pci_lookup_segment(int segment, int bus)
{
	struct acpipci_mcfg *am;

	SLIST_FOREACH(am, &acpipci_mcfgs, am_list) {
		if (segment == am->am_segment &&
		    bus >= am->am_min_bus && bus <= am->am_max_bus)
			return &am->am_pc;
	}

	return &acpipci_dummy_chipset;
}
