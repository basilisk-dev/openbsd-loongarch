/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_MAINBUS_H_
#define _MACHINE_MAINBUS_H_
#include <machine/bus.h>

struct mainbus_attach_args {
    const char *ma_name;
    void *ma_node;
    unsigned int ma_cpuid;
    bus_space_tag_t ma_iot;
    bus_dma_tag_t ma_dmat;
};
#endif
