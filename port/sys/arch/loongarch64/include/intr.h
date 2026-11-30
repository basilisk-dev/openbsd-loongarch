/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_INTR_H_
#define _MACHINE_INTR_H_
#ifdef _KERNEL
#define IPL_NONE 0
#define IPL_SOFTCLOCK 2
#define IPL_SOFTNET 3
#define IPL_SOFTTTY 4
#define IPL_BIO 5
#define IPL_NET 6
#define IPL_TTY 7
#define IPL_VM 8
#define IPL_AUDIO 9
#define IPL_CLOCK 10
#define IPL_SCHED IPL_CLOCK
#define IPL_STATCLOCK IPL_CLOCK
#define IPL_HIGH 11
#define IPL_IPI 12
#define NIPL 13
#define IPL_MPFLOOR IPL_TTY
#define IPL_IRQMASK 0xf
#define IPL_FLAGMASK 0xf00
#define IPL_MPSAFE 0x100
#define IST_NONE 0
#define IST_PULSE 1
#define IST_EDGE 2
#define IST_LEVEL 3
#define IST_LEVEL_LOW IST_LEVEL
#define IST_LEVEL_HIGH 4
#define IST_EDGE_FALLING IST_EDGE
#define IST_EDGE_RISING 5
#define IST_EDGE_BOTH 6
#define __USE_MI_SOFTINTR
#include <sys/softintr.h>
#ifndef _LOCORE
struct trapframe;
void loongarch_cpu_intr(struct trapframe *);
void loongarch_cpu_intr_establish(int, int,
    void (*)(void *, struct trapframe *), void *);
void loongarch_cpu_intr_disestablish(int);
void loongarch_intr_enable(int, int);
void loongarch_intr_disable(int);
int splraise(int);
int spllower(int);
void splx(int);
void intr_barrier(void *);
void softintr(int);
#ifdef DIAGNOSTIC
extern int splassert_ctl;
void splassert_fail(int, int, const char *);
void loongarch_splassert_check(int, const char *);
#define splassert(want) do { \
    if (splassert_ctl > 0) loongarch_splassert_check((want), __func__); \
} while (0)
#else
#define splassert(want) ((void)0)
#endif
#define splsoftassert(want) splassert(want)
#define _splraise(x) splraise(x)
#define splsoftclock() splraise(IPL_SOFTCLOCK)
#define splsoftnet() splraise(IPL_SOFTNET)
#define splsofttty() splraise(IPL_SOFTTTY)
#define splbio() splraise(IPL_BIO)
#define splnet() splraise(IPL_NET)
#define spltty() splraise(IPL_TTY)
#define splvm() splraise(IPL_VM)
#define splaudio() splraise(IPL_AUDIO)
#define splclock() splraise(IPL_CLOCK)
#define splsched() splraise(IPL_SCHED)
#define splstatclock() splraise(IPL_STATCLOCK)
#define splhigh() splraise(IPL_HIGH)
#define spl0() spllower(IPL_NONE)
#endif
#endif
#endif
