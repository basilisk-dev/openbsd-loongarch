/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_INTC_H_
#define _MACHINE_INTC_H_
#include <machine/bus.h>
struct la_acpi_topology;
void loongarch_intc_init_acpi(const struct la_acpi_topology *);
extern bus_addr_t loongarch_msi_address;
void *loongarch_intc_msi_establish(int, int (*)(void *), void *, unsigned int *);
void loongarch_intc_init(bus_addr_t, unsigned long);
void *loongarch_intc_establish(unsigned int, int, int (*)(void *), void *);
void *loongarch_intc_establish_gsi(unsigned int, int, int, int,
    int (*)(void *), void *);
/* Process context only; a remote CPU may sleep waiting for CPU0 callbacks. */
void loongarch_intc_disestablish(void *);
#endif
