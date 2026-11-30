/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/bus.h>
#include <dev/cons.h>
#include <dev/ic/comreg.h>
#include <dev/ic/ns16550reg.h>

int
probe_console(void)
{
    struct consdev *saved = cn_tab, *installed;
    unsigned long window = csr_read(LA_CSR_DMW2);
    unsigned long ie = csr_read(LA_CSR_CRMD) & LA_CRMD_IE;
    bus_space_tag_t t = &loongarch64_bs_tag;
    bus_space_handle_t h;
    int ok = 1, ready = 0;
    const char *message = "PASS: OpenBSD early console transmit and loopback receive\r\n";

    consinit();
    installed = cn_tab;
    ok &= installed != NULL && installed->cn_dev == NODEV;
    ok &= bus_space_map(t, 0x1fe001e0, COM_NPORTS, 0, &h) == 0;
    ok &= bus_space_read_1(t, h, com_lctl) == LCR_8BITS;
    ok &= bus_space_read_1(t, h, com_ier) == 0;
    /* Repeated consinit must leave an installed console alone. */
    bus_space_write_1(t, h, com_scratch, 0x73);
    consinit();
    ok &= cn_tab == installed && bus_space_read_1(t, h, com_scratch) == 0x73;
    cn_tab->cn_pollc(NODEV, 1);
    bus_space_write_1(t, h, com_mcr, MCR_LOOPBACK | MCR_DTR | MCR_RTS);
    cn_tab->cn_putc(NODEV, 0x5a);
    for (int i = 0; i < 100000; i++) {
        if (bus_space_read_1(t, h, com_lsr) & LSR_RXRDY) {
            ready = 1;
            break;
        }
    }
    ok &= ready;
    if (ready)
        ok &= cn_tab->cn_getc(NODEV) == 0x5a;
    bus_space_write_1(t, h, com_mcr, MCR_DTR | MCR_RTS);
    cn_tab->cn_pollc(NODEV, 0);
    ok &= (csr_read(LA_CSR_CRMD) & LA_CRMD_IE) == ie;
    if (ok)
        for (; *message; message++)
            cn_tab->cn_putc(NODEV, *message);
    cn_tab = saved;
    csr_write(LA_CSR_DMW2, window);
    __asm__ volatile("ibar 0" ::: "memory");
    return ok;
}
