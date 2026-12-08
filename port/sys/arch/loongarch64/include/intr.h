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
/* Reserved wake flag; suspend/resume is not implemented yet. */
#define IPL_WAKEUP 0x200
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
#include <sys/types.h>
#include <machine/cpufunc.h>
#include <sys/queue.h>
struct cpu_info;
struct interrupt_controller {
	int	ic_node;
	void	*ic_cookie;
	void	*(*ic_establish)(void *, int *, int, struct cpu_info *,
		    int (*)(void *), void *, char *);
	void	*(*ic_establish_msi)(void *, uint64_t *, uint64_t *, int,
		    struct cpu_info *, int (*)(void *), void *, char *);
	void	 (*ic_disestablish)(void *);
	void	 (*ic_enable)(void *);
	void	 (*ic_disable)(void *);
	void	 (*ic_route)(void *, int, struct cpu_info *);
	void	 (*ic_cpu_enable)(void);
	void	 (*ic_barrier)(void *);

	LIST_ENTRY(interrupt_controller) ic_list;
	uint32_t ic_phandle;
	uint32_t ic_cells;
};

int loongarch_intr_get_parent(int);
void loongarch_intr_register_fdt(struct interrupt_controller *);
void *loongarch_intr_establish_fdt(int, int, int (*)(void *), void *, char *);
void *loongarch_intr_establish_fdt_cpu(int, int, struct cpu_info *,
    int (*)(void *), void *, char *);
void *loongarch_intr_establish_fdt_idx(int, int, int, int (*)(void *),
    void *, char *);
void *loongarch_intr_establish_fdt_idx_cpu(int, int, int, struct cpu_info *,
    int (*)(void *), void *, char *);
void loongarch_intr_disestablish_fdt(void *);
void loongarch_intr_enable_fdt(void *);
void loongarch_intr_disable_fdt(void *);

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
