/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/device.h>
#include <sys/extent.h>
#include <sys/malloc.h>
#include <sys/mutex.h>
#include <machine/mainbus.h>
#include <machine/intc.h>
#include <dev/ofw/fdt.h>
#include <dev/pci/pcivar.h>

/* QEMU virt PCH MSI doorbell and EIOINTC message-vector range. */
#define PCIE_MSI_ADDR 0x2ff00000UL
#define PCIE_MSI_FIRST 32
#define PCIE_MSI_COUNT 224
struct pcie_intr_cookie {
	pci_intr_handle_t ih;
	void *handler;
	unsigned int irq;
};
struct pcie_softc {
	struct device sc_dev;
	struct machine_pci_chipset sc_pc;
	void *sc_node;
	struct bus_space sc_io;
	bus_space_tag_t sc_bst;
	bus_space_handle_t sc_cfg;
	unsigned int sc_first, sc_last;
	struct extent *sc_ioex, *sc_memex, *sc_busex;
	struct mutex sc_msi_lock;
	struct pcie_intr_cookie *sc_msi[PCIE_MSI_COUNT];
};

static int
pcie_match(struct device *parent, void *match, void *aux)
{
	struct mainbus_attach_args *ma = aux;
	return strcmp(ma->ma_name, "pcie") == 0 && ma->ma_node &&
	    fdt_is_compatible(ma->ma_node, "pci-host-ecam-generic");
}

static void
pcie_attach_hook(struct device *parent, struct device *self,
    struct pcibus_attach_args *pba)
{
	/* No firmware-assigned bus fixups on QEMU virt. */
}

static int
pcie_maxdevs(void *v, int bus)
{
	struct pcie_softc *sc = v;
	return bus >= sc->sc_first && bus <= sc->sc_last ? 32 : 0;
}

static pcitag_t
pcie_tag(void *v, int bus, int dev, int fn)
{
	KASSERT(bus >= 0 && bus < 256 && dev >= 0 && dev < 32 && fn >= 0 && fn < 8);
	return ((pcitag_t)bus << 20) | (dev << 15) | (fn << 12);
}

static void
pcie_untag(void *v, pcitag_t tag, int *bus, int *dev, int *fn)
{
	if (bus) *bus = (tag >> 20) & 255;
	if (dev) *dev = (tag >> 15) & 31;
	if (fn) *fn = (tag >> 12) & 7;
}

static int
pcie_conf_size(void *v, pcitag_t tag)
{
	return 4096;
}

static int
pcie_valid(struct pcie_softc *sc, pcitag_t tag, int reg)
{
	return !(tag & ~0x0ffff000UL) && (tag >> 20) >= sc->sc_first &&
	    (tag >> 20) <= sc->sc_last && reg >= 0 && reg < 4096 && !(reg & 3);
}

static pcireg_t
pcie_read(void *v, pcitag_t tag, int reg)
{
	struct pcie_softc *sc = v;
	if (!pcie_valid(sc, tag, reg))
		return 0xffffffff;
	return bus_space_read_4(sc->sc_bst, sc->sc_cfg,
	    tag - ((bus_size_t)sc->sc_first << 20) + reg);
}

static void
pcie_write(void *v, pcitag_t tag, int reg, pcireg_t val)
{
	struct pcie_softc *sc = v;
	if (pcie_valid(sc, tag, reg))
		bus_space_write_4(sc->sc_bst, sc->sc_cfg,
		    tag - ((bus_size_t)sc->sc_first << 20) + reg, val);
}

static int
pcie_probe(void *v, struct pci_attach_args *pa)
{
	/* All ECAM functions may be enumerated; no platform filtering. */
	return 0;
}

/* Match the root-bus address and MI-swizzled pin against the firmware's
 * interrupt-map. QEMU's parent specifier has no address cells and two IRQ
 * cells (input, trigger). Only level-high PCH PIC inputs are supported. */
static int
pcie_intr_map(struct pci_attach_args *pa, pci_intr_handle_t *ih)
{
	struct pcie_softc *sc = pa->pa_pc->pc_conf_v;
	uint32_t *mask, *map, key[4];
	int len, i, j;
	void *parent;

	memset(ih, 0, sizeof(*ih));
	if (pa->pa_intrpin < 1 || pa->pa_intrpin > 4 ||
	    fdt_node_property(sc->sc_node, "interrupt-map-mask", (char **)&mask) != 16)
		return EINVAL;
	len = fdt_node_property(sc->sc_node, "interrupt-map", (char **)&map);
	if (len <= 0 || len % 28)
		return EINVAL;
	key[0] = pa->pa_intrtag >> 4; /* ECAM BDF -> OF PCI phys.hi. */
	key[1] = key[2] = 0;
	key[3] = pa->pa_intrpin;
	for (i = 0; i < len / 4; i += 7) {
		for (j = 0; j < 4; j++)
			if ((key[j] & betoh32(mask[j])) != (betoh32(map[i+j]) & betoh32(mask[j])))
				break;
		if (j != 4)
			continue;
		parent = fdt_find_phandle(betoh32(map[i+4]));
		if (!parent || !fdt_is_compatible(parent, "loongson,pch-pic-1.0") ||
		    betoh32(map[i+5]) >= 32 || betoh32(map[i+6]) != 4)
			return EOPNOTSUPP;
		ih->ih_pc = pa->pa_pc;
		ih->ih_tag = pa->pa_tag;
		ih->ih_intrpin = betoh32(map[i+5]);
		ih->ih_type = PCI_INTX;
		ih->ih_dmat = pa->pa_dmat;
		return 0;
	}
	return ENOENT;
}
static const char *
pcie_intr_string(void *v, pci_intr_handle_t ih)
{
	static char text[32];
	if (ih.ih_type == PCI_MSI) return "msi";
	if (ih.ih_type == PCI_MSIX) return "msix";
	snprintf(text, sizeof(text), "PCH irq %d", ih.ih_intrpin);
	return text;
}
/* Reserve before controller/device programming. A published cookie's handle
 * is immutable; failed establishment releases its reservation under this lock.
 */
static int
pcie_msi_reserve(struct pcie_softc *sc, struct pcie_intr_cookie *cookie)
{
	unsigned int slot, i;
	struct pcie_intr_cookie *existing;

	mtx_enter(&sc->sc_msi_lock);
	for (i = 0; i < PCIE_MSI_COUNT; i++) {
		existing = sc->sc_msi[i];
		if (existing && existing->ih.ih_tag == cookie->ih.ih_tag &&
		    existing->ih.ih_type == cookie->ih.ih_type &&
		    existing->ih.ih_intrpin == cookie->ih.ih_intrpin)
			goto unavailable;
	}
	for (slot = 0; slot < PCIE_MSI_COUNT && sc->sc_msi[slot]; slot++)
		;
	if (slot == PCIE_MSI_COUNT)
		goto unavailable;
	cookie->irq = PCIE_MSI_FIRST + slot;
	sc->sc_msi[slot] = cookie;
	mtx_leave(&sc->sc_msi_lock);
	return 1;
unavailable:
	mtx_leave(&sc->sc_msi_lock);
	return 0;
}

static void
pcie_msi_release(struct pcie_softc *sc, struct pcie_intr_cookie *cookie)
{
	unsigned int slot = cookie->irq - PCIE_MSI_FIRST;

	KASSERT(slot < PCIE_MSI_COUNT);
	mtx_enter(&sc->sc_msi_lock);
	KASSERT(sc->sc_msi[slot] == cookie);
	sc->sc_msi[slot] = NULL;
	mtx_leave(&sc->sc_msi_lock);
}

static void *
pcie_intr_establish(void *v, pci_intr_handle_t ih, int level,
    struct cpu_info *ci, int (*fn)(void *), void *arg, char *name)
{
	struct pcie_softc *sc = v;
	struct pcie_intr_cookie *cookie;

	if (ci && ci != &cpu_info_primary)
		return NULL;
	if (ih.ih_type != PCI_INTX && ih.ih_type != PCI_MSI && ih.ih_type != PCI_MSIX)
		return NULL;
	cookie = malloc(sizeof(*cookie), M_DEVBUF, M_NOWAIT | M_ZERO);
	if (!cookie)
		return NULL;
	cookie->ih = ih;
	if (ih.ih_type == PCI_INTX)
		cookie->irq = ih.ih_intrpin;
	else if (!pcie_msi_reserve(sc, cookie)) {
		free(cookie, M_DEVBUF, sizeof(*cookie));
		return NULL;
	}
	cookie->handler = loongarch_intc_establish(cookie->irq, level, fn, arg);
	if (!cookie->handler) {
		if (ih.ih_type != PCI_INTX)
			pcie_msi_release(sc, cookie);
		free(cookie, M_DEVBUF, sizeof(*cookie));
		return NULL;
	}
	if (ih.ih_type != PCI_INTX) {
		if (ih.ih_type == PCI_MSIX)
			pci_msix_enable(ih.ih_pc, ih.ih_tag, sc->sc_bst,
			    ih.ih_intrpin, PCIE_MSI_ADDR, cookie->irq);
		else
			pci_msi_enable(ih.ih_pc, ih.ih_tag, PCIE_MSI_ADDR, cookie->irq);
	}
	return cookie;
}
static void
pcie_intr_disestablish(void *v, void *arg)
{
	struct pcie_softc *sc = v;
	struct pcie_intr_cookie *cookie = arg;
	pci_intr_handle_t ih = cookie->ih;
	pcireg_t reg;
	int off;
	if (ih.ih_type == PCI_MSI) {
		if (pci_get_capability(ih.ih_pc, ih.ih_tag, PCI_CAP_MSI, &off, &reg))
			pci_conf_write(ih.ih_pc, ih.ih_tag, off, reg & ~PCI_MSI_MC_MSIE);
	} else if (ih.ih_type == PCI_MSIX) {
		bus_space_handle_t table;
		if (pci_msix_table_map(ih.ih_pc, ih.ih_tag, sc->sc_bst, &table) == 0) {
			reg = bus_space_read_4(sc->sc_bst, table, PCI_MSIX_VC(ih.ih_intrpin));
			bus_space_write_4(sc->sc_bst, table, PCI_MSIX_VC(ih.ih_intrpin),
			    reg | PCI_MSIX_VC_MASK);
			bus_space_barrier(sc->sc_bst, table, PCI_MSIX_VC(ih.ih_intrpin), 4,
			    BUS_SPACE_BARRIER_WRITE);
			pci_msix_table_unmap(ih.ih_pc, ih.ih_tag, sc->sc_bst, table);
		}
	}
	loongarch_intc_disestablish(cookie->handler);
	if (ih.ih_type != PCI_INTX)
		pcie_msi_release(sc, cookie);
	free(cookie, M_DEVBUF, sizeof(*cookie));
}

static uint64_t
cells64(uint32_t *p)
{
	return ((uint64_t)betoh32(p[0]) << 32) | betoh32(p[1]);
}

static int
pcie_bus_print(void *aux, const char *parent)
{
	struct pcibus_attach_args *pba = aux;
	if (parent)
		printf("pci at %s", parent);
	printf(" bus %d", pba->pba_bus);
	return UNCONF;
}

static void
pcie_attach(struct device *parent, struct device *self, void *aux)
{
	struct pcie_softc *sc = (struct pcie_softc *)self;
	struct mainbus_attach_args *ma = aux;
	struct pcibus_attach_args pba = {0};
	struct fdt_reg reg;
	uint32_t *p;
	int len, i, nmem = 0;

	mtx_init(&sc->sc_msi_lock, IPL_HIGH);
	sc->sc_node = ma->ma_node;
	sc->sc_bst = ma->ma_iot;
	sc->sc_io = *ma->ma_iot;
	if (fdt_node_property(ma->ma_node, "dma-coherent", (char **)&p) < 0)
		panic("pcie: noncoherent DMA is not supported");
	if (fdt_node_property(ma->ma_node, "bus-range", (char **)&p) != 8)
		panic("pcie: missing bus range");
	sc->sc_first = betoh32(p[0]);
	sc->sc_last = betoh32(p[1]);
	if (sc->sc_first > sc->sc_last || sc->sc_last > 255 ||
	    fdt_get_reg(ma->ma_node, 0, &reg) ||
	    reg.size < ((uint64_t)(sc->sc_last - sc->sc_first + 1) << 20) ||
	    bus_space_map(sc->sc_bst, reg.addr, reg.size, 0, &sc->sc_cfg))
		panic("pcie: invalid ECAM range");
	len = fdt_node_property(ma->ma_node, "ranges", (char **)&p);
	if (len <= 0 || len % 28)
		panic("pcie: invalid address ranges");
	/* Keep holes reserved, including the RAM between MMIO windows. */
	sc->sc_memex = extent_create("pcimem", 0, (1UL << 48) - 1,
	    M_DEVBUF, NULL, 0, EX_NOWAIT | EX_FILLED);
	if (!sc->sc_memex)
		panic("pcie: memory extent allocation failed");
	for (i = 0; i < len / 4; i += 7) {
		unsigned int type = (betoh32(p[i]) >> 24) & 3;
		uint64_t pci = cells64(p + i + 1), cpu = cells64(p + i + 3);
		uint64_t size = cells64(p + i + 5);
		if (!size || cpu >= (1UL << 48) || size > (1UL << 48) - cpu ||
		    pci > cpu)
			panic("pcie: invalid address window");
		if (type == 1 && sc->sc_ioex == NULL) {
			sc->sc_io.bus_base = cpu - pci;
			sc->sc_ioex = extent_create("pciio", pci, pci + size - 1,
			    M_DEVBUF, NULL, 0, EX_NOWAIT);
		} else if (type == 2 || type == 3) {
			if (pci != cpu)
				panic("pcie: translated memory window not supported");
			if (extent_free(sc->sc_memex, pci, size, EX_NOWAIT))
				panic("pcie: invalid memory extent");
			nmem++;
		}
	}
	if (!sc->sc_ioex || !nmem)
		panic("pcie: missing IO or memory window");
	sc->sc_busex = extent_create("pcibus", sc->sc_first, sc->sc_last,
	    M_DEVBUF, NULL, 0, EX_NOWAIT);
	if (!sc->sc_busex)
		panic("pcie: bus extent allocation failed");
	sc->sc_pc = (struct machine_pci_chipset) {
		.pc_conf_v = sc, .pc_attach_hook = pcie_attach_hook,
		.pc_bus_maxdevs = pcie_maxdevs, .pc_make_tag = pcie_tag,
		.pc_decompose_tag = pcie_untag, .pc_conf_size = pcie_conf_size,
		.pc_conf_read = pcie_read, .pc_conf_write = pcie_write,
		.pc_probe_device_hook = pcie_probe, .pc_intr_v = sc,
		.pc_intr_map = pcie_intr_map, .pc_intr_map_msi = _pci_intr_map_msi,
		.pc_intr_map_msivec = _pci_intr_map_msivec, .pc_intr_map_msix = _pci_intr_map_msix,
		.pc_intr_string = pcie_intr_string, .pc_intr_establish = pcie_intr_establish,
		.pc_intr_disestablish = pcie_intr_disestablish,
	};
	printf(": ECAM, buses %u-%u\n", sc->sc_first, sc->sc_last);
	pba.pba_busname = "pci";
	pba.pba_iot = &sc->sc_io;
	pba.pba_memt = sc->sc_bst;
	pba.pba_dmat = ma->ma_dmat;
	pba.pba_pc = &sc->sc_pc;
	pba.pba_flags = PCI_FLAGS_IO_ENABLED | PCI_FLAGS_MEM_ENABLED | PCI_FLAGS_MSI_ENABLED;
	pba.pba_ioex = sc->sc_ioex;
	pba.pba_memex = sc->sc_memex;
	pba.pba_busex = sc->sc_busex;
	pba.pba_bus = sc->sc_first;
	config_found(self, &pba, pcie_bus_print);
}

const struct cfattach pcie_ca = { sizeof(struct pcie_softc), pcie_match, pcie_attach };
struct cfdriver pcie_cd = { NULL, "pcie", DV_DULL };
