/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_CPUFUNC_H_
#define _MACHINE_CPUFUNC_H_
#include <machine/loongarchreg.h>

#define csr_read(reg) ({ unsigned long _value; \
    __asm__ volatile("csrrd %0, %1" : "=r"(_value) : "i"(reg)); _value; })
#define csr_write(reg, value) do { unsigned long _value = (value); \
    __asm__ volatile("csrwr %0, %1" : "+r"(_value) : "i"(reg) : "memory"); \
} while (0)

static __inline unsigned long
intr_disable(void)
{
    unsigned long old = 0;
    __asm__ volatile("csrxchg %0, %1, %2" : "+r"(old) :
        "r"((unsigned long)LA_CRMD_IE), "i"(LA_CSR_CRMD) : "memory");
    return old & LA_CRMD_IE;
}

static __inline void
intr_restore(unsigned long state)
{
    state &= LA_CRMD_IE;
    __asm__ volatile("csrxchg %0, %1, %2" : "+r"(state) :
        "r"((unsigned long)LA_CRMD_IE), "i"(LA_CSR_CRMD) : "memory");
}

static __inline void
intr_enable(void)
{
    intr_restore(LA_CRMD_IE);
}

static __inline unsigned int
cpucfg(unsigned int index)
{
    unsigned long value;
    __asm__ volatile("cpucfg %0, %1" : "=r"(value) : "r"((unsigned long)index));
    return (unsigned int)value;
}

static __inline unsigned long
cpu_counter(void)
{
    unsigned long value, id;
    __asm__ volatile("rdtime.d %0, %1" : "=r"(value), "=r"(id));
    return value;
}
#endif
