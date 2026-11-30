/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_TCB_H_
#define _MACHINE_TCB_H_
#ifdef _KERNEL
#include <machine/pcb.h>
#include <machine/frame.h>
#define TCB_GET(p) ((void *)((struct pcb *)(p)->p_addr)->pcb_tf->tf_tp)
#define TCB_SET(p, addr) do { \
    ((struct pcb *)(p)->p_addr)->pcb_tf->tf_tp = (register_t)(addr); \
} while (0)
#else
#define TLS_VARIANT 1
/* The ELF thread pointer addresses static TLS, after the two TCB words. */
#define TCB_OFFSET 16
static __inline void *
__loongarch_read_tcb(void)
{
    void *value;
    __asm__ volatile("move %0, $tp" : "=r"(value));
    return value;
}
#define TCB_GET() __loongarch_read_tcb()
#endif
#endif
