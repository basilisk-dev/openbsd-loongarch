/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/bus.h>
#include <machine/intc.h>
#include <machine/timer.h>
#include <dev/ic/comreg.h>
#include <dev/ic/ns16550reg.h>
extern volatile unsigned long probe_cpu_intr_active;
static bus_space_handle_t uart;
static volatile int received, shared, good;
static int claim;

static int
shared_callback(void *arg)
{
    good &= curcpu()->ci_cpl == IPL_NET && arg == (void *)&shared;
    shared++;
    return 0;
}
static int
uart_callback(void *arg)
{
    good &= curcpu()->ci_cpl == IPL_TTY && curcpu()->ci_idepth == 1;
    if (!(bus_space_read_1(&loongarch64_bs_tag, uart, com_lsr) & LSR_RXRDY))
        return 0;
    good &= bus_space_read_1(&loongarch64_bs_tag, uart, com_data) == 0x69;
    received++;
    return claim;
}

int
probe_intc(void)
{
    unsigned long state = intr_disable(), start;
    unsigned long dmw = csr_read(LA_CSR_DMW2);
    int oldipl = curcpu()->ci_cpl;
    uint8_t ier, mcr;
    void *a, *b;
    good = 1;
    csr_write(LA_CSR_DMW2, 0x8000000000000001UL);
    __asm__ volatile("ibar 0" ::: "memory");
    good &= bus_space_map(&loongarch64_bs_tag, 0x1fe001e0, 8, 0, &uart) == 0;
    ier = bus_space_read_1(&loongarch64_bs_tag, uart, com_ier);
    mcr = bus_space_read_1(&loongarch64_bs_tag, uart, com_mcr);
    loongarch_intc_init(0x10000000, 0x1400);
    a = loongarch_intc_establish(2, IPL_NET | IPL_MPSAFE,
        shared_callback, (void *)&shared);
    b = loongarch_intc_establish(2, IPL_TTY, uart_callback, NULL);
    good &= a != NULL && b != NULL;
    good &= loongarch_intc_establish(256, IPL_TTY, uart_callback, NULL) == NULL;
    probe_cpu_intr_active = 1;
    splraise(IPL_BIO);
    bus_space_write_1(&loongarch64_bs_tag, uart, com_mcr, MCR_LOOPBACK | MCR_IENABLE);
    bus_space_write_1(&loongarch64_bs_tag, uart, com_ier, IER_ERXRDY);
    bus_space_write_1(&loongarch64_bs_tag, uart, com_data, 0x69);
    intr_enable();
    start = cpu_counter();
    while (!(csr_read(LA_CSR_ESTAT) & (1UL << 3)) &&
        cpu_counter() - start < loongarch_timer_frequency / 10)
        CPU_BUSY_CYCLE();
    good &= (csr_read(LA_CSR_ESTAT) & (1UL << 3)) != 0;
    good &= received == 0 && shared == 0;
    spl0();
    start = cpu_counter();
    while (received == 0 && cpu_counter() - start < loongarch_timer_frequency / 10)
        CPU_BUSY_CYCLE();
    intr_disable();
    good &= received == 1 && shared == 1;
    good &= !(csr_read(LA_CSR_ESTAT) & (1UL << 3));
    /* A polling consumer can drain a shared event before its owner claims
     * it. The first round deliberately returns zero after draining RX. */
    claim = 1;
    loongarch_intc_disestablish(a);
    /* Removing one sharer must preserve delivery to the other. */
    bus_space_write_1(&loongarch64_bs_tag, uart, com_data, 0x69);
    intr_enable();
    start = cpu_counter();
    while (received < 2 && cpu_counter() - start < loongarch_timer_frequency / 10)
        CPU_BUSY_CYCLE();
    intr_disable();
    good &= received == 2 && shared == 1;
    loongarch_intc_disestablish(b);
    /* The source remains disabled after the last shared handler is removed. */
    bus_space_write_1(&loongarch64_bs_tag, uart, com_data, 0x69);
    delay(100);
    good &= !(csr_read(LA_CSR_ESTAT) & (1UL << 3));
    (void)bus_space_read_1(&loongarch64_bs_tag, uart, com_data);
    bus_space_write_1(&loongarch64_bs_tag, uart, com_ier, ier);
    bus_space_write_1(&loongarch64_bs_tag, uart, com_mcr, mcr);
    loongarch_cpu_intr_disestablish(3);
    probe_cpu_intr_active = 0;
    splx(oldipl);
    csr_write(LA_CSR_DMW2, dmw);
    __asm__ volatile("ibar 0" ::: "memory");
    intr_restore(state);
    return good;
}
