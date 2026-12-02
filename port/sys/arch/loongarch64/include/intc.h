/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_INTC_H_
#define _MACHINE_INTC_H_
#include <machine/bus.h>
void loongarch_intc_init(bus_addr_t, unsigned long);
void *loongarch_intc_establish(unsigned int, int, int (*)(void *), void *);
/* Process context only; a remote CPU may sleep waiting for CPU0 callbacks. */
void loongarch_intc_disestablish(void *);
#endif
