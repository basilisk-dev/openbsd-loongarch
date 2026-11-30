/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/device.h>
#include <sys/tty.h>
#include <machine/mainbus.h>
#include <machine/intc.h>
#include <dev/ofw/fdt.h>
#include <dev/ic/comreg.h>
#include <dev/ic/comvar.h>

static int
com_mainbus_match(struct device *parent, void *match, void *aux)
{
	struct mainbus_attach_args *ma = aux;
	return strcmp(ma->ma_name, "com") == 0 && ma->ma_node &&
	    fdt_is_compatible(ma->ma_node, "ns16550a");
}

static void
com_mainbus_attach(struct device *parent, struct device *self, void *aux)
{
	struct com_softc *sc = (struct com_softc *)self;
	struct mainbus_attach_args *ma = aux;
	struct fdt_reg reg;
	uint32_t *prop;
	unsigned int irq;
	void *controller;

	if (fdt_get_reg(ma->ma_node, 0, &reg) || reg.size < COM_NPORTS ||
	    fdt_node_property(ma->ma_node, "interrupts", (char **)&prop) != 8)
		panic("com: invalid QEMU UART resources");
	irq = betoh32(prop[0]);
	if (irq >= 32 || betoh32(prop[1]) != 4 ||
	    fdt_node_property(ma->ma_node, "interrupt-parent", (char **)&prop) != 4)
		panic("com: unsupported interrupt route");
	controller = fdt_find_phandle(betoh32(prop[0]));
	if (!controller || !fdt_is_compatible(controller, "loongson,pch-pic-1.0"))
		panic("com: unsupported interrupt controller");
	sc->sc_iot = ma->ma_iot;
	sc->sc_iobase = reg.addr;
	sc->sc_uarttype = COM_UART_16550A;
	sc->sc_reg_width = 1;
	sc->sc_reg_shift = 0;
	/* QEMU virt serial_mm_init uses baudbase=115200, hence a 1.8432MHz
	 * input clock. Its FDT currently advertises 100MHz; that would program
	 * the wrong divisor. This attachment is for the QEMU virt platform. */
	sc->sc_frequency = COM_FREQ;
	if (bus_space_map(sc->sc_iot, reg.addr, reg.size, 0, &sc->sc_ioh))
		panic("com: cannot map UART");
	if (reg.addr == 0x1fe001e0 &&
	    comcnattach(sc->sc_iot, reg.addr, B115200, sc->sc_frequency,
	    CS8 | CREAD | HUPCL))
		panic("com: console handoff failed");
	com_attach_subr(sc);
	if (loongarch_intc_establish(irq, IPL_TTY, comintr, sc) == NULL)
		panic("com: cannot establish interrupt");
}

const struct cfattach com_mainbus_ca = {
	sizeof(struct com_softc), com_mainbus_match, com_mainbus_attach,
	NULL, com_activate
};
