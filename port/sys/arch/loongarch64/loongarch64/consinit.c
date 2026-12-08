/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/bus.h>
#include <machine/vmparam.h>
#include <machine/bootinfo.h>
#include <dev/cons.h>
#include <dev/ic/comreg.h>
#include <dev/ic/ns16550reg.h>
#include "efifb.h"

int loongarch_efifb_cnattach(const struct loongarch_bootfb *);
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
		/* Never probe QEMU's UART on an ACPI-only physical platform. */
		panic("consinit: no supported EFI framebuffer");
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
