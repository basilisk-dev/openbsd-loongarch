/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>
#include <machine/bus.h>
#include <machine/vmparam.h>
#include <machine/bootinfo.h>
#include <machine/acpi_boot.h>
#include <sys/tty.h>
#include <dev/cons.h>
#include <dev/ic/comreg.h>
#include <dev/ic/ns16550reg.h>
#include <dev/ic/comvar.h>
#include <dev/acpi/acpireg.h>
#include "efifb.h"

int loongarch_efifb_cnattach(const struct loongarch_bootfb *);
int loongarch_acpi_init_early(const struct loongarch_bootinfo *);
static const struct loongarch_bootinfo *efi_info;

void
loongarch_consinit_efi(const struct loongarch_bootinfo *info)
{
	efi_info = info;
}

/* Initial QEMU virt console. The later com attachment must take over cn_tab
 * and assign a tty device number before userspace can open /dev/console.
 */
#define VIRT_CONSOLE_PA 0x1fe001e0UL
struct consdev *cn_tab;
static bus_space_handle_t console_handle;

static int
early_getc(dev_t dev)
{
	unsigned long state = intr_disable();
	int c;
	(void)dev;
	while (!(bus_space_read_1(&loongarch64_bs_tag, console_handle,
	    com_lsr) & LSR_RXRDY))
		;
	c = bus_space_read_1(&loongarch64_bs_tag, console_handle, com_data);
	intr_restore(state);
	return c;
}

static void
early_putc(dev_t dev, int c)
{
	unsigned long state = intr_disable();
	(void)dev;
	while (!(bus_space_read_1(&loongarch64_bs_tag, console_handle,
	    com_lsr) & LSR_TXRDY))
		;
	bus_space_write_1(&loongarch64_bs_tag, console_handle, com_data, c);
	intr_restore(state);
}

static void
early_pollc(dev_t dev, int on)
{
	/* This early console is always polled and never enables UART IRQs. */
	(void)dev;
	(void)on;
}

static struct consdev early_console = {
	.cn_getc = early_getc,
	.cn_putc = early_putc,
	.cn_pollc = early_pollc,
	.cn_dev = NODEV,
	.cn_pri = CN_HIGHPRI,
};

static int
spcr_console(void)
{
	const struct la_acpi_table *table = &loongarch_acpi_tables.spcr;
	const struct acpi_spcr *spcr;
	uint64_t address;
	unsigned int rate, divisor;
	uint8_t lcr;
	if (table->size < sizeof(*spcr))
		return ENXIO;
	spcr = (void *)PHYS_TO_DMAP(table->address);
	if (spcr->interface_type != SPCR_16550 ||
	    spcr->base_address.address_space_id != GAS_SYSTEM_MEMORY ||
	    spcr->base_address.register_bit_offset != 0 ||
	    (spcr->base_address.access_size != 0 && spcr->base_address.access_size != 1) ||
	    spcr->parity != 0 || spcr->stop_bits != 1)
		return EOPNOTSUPP;
	switch (spcr->baud_rate) {
	case 3: rate = 9600; break;
	case 4: rate = 19200; break;
	case 6: rate = 57600; break;
	case 7: rate = 115200; break;
	default: return EOPNOTSUPP;
	}
	memcpy(&address, &spcr->base_address.address, sizeof(address));
	if (!address || bus_space_map(&loongarch64_bs_tag, address, COM_NPORTS,
	    0, &console_handle))
		return ENXIO;
	/* Preserve firmware's baud divisor instead of assuming a UART clock. */
	lcr = bus_space_read_1(&loongarch64_bs_tag, console_handle, com_lctl);
	bus_space_write_1(&loongarch64_bs_tag, console_handle, com_lctl, lcr | LCR_DLAB);
	divisor = bus_space_read_1(&loongarch64_bs_tag, console_handle, com_dlbl);
	divisor |= bus_space_read_1(&loongarch64_bs_tag, console_handle, com_dlbh) << 8;
	bus_space_write_1(&loongarch64_bs_tag, console_handle, com_lctl, lcr);
	if (!divisor || divisor > INT_MAX / (rate * 16))
		return EINVAL;
	comconsiot = &loongarch64_bs_tag;
	comconsioh = console_handle;
	comconsaddr = address;
	comconsrate = rate;
	comconsfreq = divisor * rate * 16;
	comconscflag = CS8 | CREAD | HUPCL;
	cn_tab = &early_console;
	return 0;
}

void
consinit(void)
{
	bus_space_tag_t t = &loongarch64_bs_tag;
	unsigned long state;

	if (cn_tab != NULL)
		return;
	state = intr_disable();
	/* Establish the PLV0-only, strongly ordered MMIO window before mapping. */
	csr_write(LA_CSR_DMW2, IO_DMAP_BASE | 1);
	__asm__ volatile("ibar 0" ::: "memory");
	if (efi_info != NULL && efi_info->fdt == 0) {
#if NEFIFB > 0
		if (loongarch_efifb_cnattach(&efi_info->framebuffer) == 0) {
			intr_restore(state);
			return;
		}
#endif
		if (loongarch_acpi_init_early(efi_info) == 0 && spcr_console() == 0) {
			intr_restore(state);
			return;
		}
		/* Never probe QEMU's UART on an ACPI-only physical platform. */
		panic("consinit: no supported EFI framebuffer or SPCR console");
	}
	if (bus_space_map(t, VIRT_CONSOLE_PA, COM_NPORTS, 0, &console_handle))
		panic("consinit: cannot map QEMU virt UART");
	/* QEMU virt supplies a 115200 baud base clock. Divisor one, 8N1. */
	bus_space_write_1(t, console_handle, com_lctl, LCR_8BITS);
	bus_space_write_1(t, console_handle, com_ier, 0);
	bus_space_write_1(t, console_handle, com_lctl, LCR_8BITS | LCR_DLAB);
	bus_space_write_1(t, console_handle, com_dlbl, 1);
	bus_space_write_1(t, console_handle, com_dlbh, 0);
	bus_space_write_1(t, console_handle, com_lctl, LCR_8BITS);
	bus_space_write_1(t, console_handle, com_fifo,
	    FIFO_ENABLE | FIFO_RCV_RST | FIFO_XMT_RST);
	bus_space_write_1(t, console_handle, com_mcr, MCR_DTR | MCR_RTS);
	cn_tab = &early_console;
	intr_restore(state);
}
