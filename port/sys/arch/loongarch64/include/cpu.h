/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_CPU_H_
#define _MACHINE_CPU_H_
/* Read-only machine configuration words, also available to userland sysctl. */
#define CPU_CPUCFG0 1
#define CPU_CPUCFG1 2
#define CPU_CPUCFG2 3
#define CPU_CPUCFG3 4
#define CPU_CPUCFG4 5
#define CPU_CPUCFG5 6
#define CPU_CPUCFG6 7
#define CPU_MAXID 8
#define CTL_MACHDEP_NAMES { \
    {0, 0}, \
    {"cpucfg0", CTLTYPE_INT}, {"cpucfg1", CTLTYPE_INT}, \
    {"cpucfg2", CTLTYPE_INT}, {"cpucfg3", CTLTYPE_INT}, \
    {"cpucfg4", CTLTYPE_INT}, {"cpucfg5", CTLTYPE_INT}, \
    {"cpucfg6", CTLTYPE_INT}, \
}
#ifdef _KERNEL
#include <machine/intr.h>
#include <machine/frame.h>
#include <machine/cpufunc.h>
#include <sys/clockintr.h>
#include <sys/device.h>
#include <sys/sched.h>
#include <sys/srp.h>
#include <uvm/uvm_percpu.h>

struct cpu_intrhand {
    void (*func)(void *, struct trapframe *);
    void *arg;
    int ipl;
};

struct cpu_info {
    struct device *ci_dev;
    struct cpu_info *ci_next;
    struct schedstate_percpu ci_schedstate;
    uint32_t ci_hwid; /* Hardware IPI/CSR ID; may be sparse. */
    uint32_t ci_cpuid; /* Dense software index, assigned at CPU registration. */
    struct cpu_info *ci_self;
    struct proc *ci_curproc;
    struct proc *ci_fpuproc;
    struct pmap *ci_curpm;
    uint32_t ci_randseed;
    struct pcb *ci_curpcb;
    struct pcb *ci_idle_pcb;
    struct clockqueue ci_queue;
    volatile int ci_timer_deferred;
    uint32_t ci_cpl;
    uint32_t ci_intenabled;
    uint32_t ci_iplmask[NIPL];
    uint32_t ci_ipending;
    uint32_t ci_idepth;
#ifdef DIAGNOSTIC
    int ci_mutex_level;
#endif
    int ci_want_resched;
#ifdef MULTIPROCESSOR
    struct srp_hazard ci_srp_hazards[SRP_HAZARD_NUM];
#define __HAVE_UVM_PERCPU
    struct uvm_pmr_cache ci_uvm;
    volatile int ci_flags;
    vaddr_t ci_initstack_end;
    volatile unsigned int ci_ipi_reason;
    volatile int ci_ddb_paused;
#endif
#ifdef GPROF
    struct gmonparam *ci_gmon;
    struct clockintr ci_gmonclock;
#endif
    char ci_panicbuf[512];
    unsigned int ci_ipi_mask;
    void (*ci_ipi_handler)(void *, unsigned int, struct trapframe *);
    void *ci_ipi_arg;
    volatile unsigned long ci_tlb_request;
    volatile unsigned long ci_tlb_done;
    unsigned int ci_pmap_depth;
    volatile unsigned int ci_hatch_state;
    struct cpu_intrhand ci_intrhand[13];
    uint32_t ci_acpi_proc_id;
};
#define CPUF_PRIMARY 0x01
#define CPUF_PRESENT 0x02
#define CPUF_RUNNING 0x04
#define CPUF_GO 0x08
#define CI_DDB_RUNNING 0
#define CI_DDB_SHOULDSTOP 1
#define CI_DDB_STOPPED 2
#define CI_DDB_ENTERDDB 3
#define CI_DDB_INDDB 4

/* Exception entry restores the kernel tp from KSAVE1 before calling C. */
static __inline struct cpu_info *
curcpu(void)
{
    struct cpu_info *ci;
    __asm__ volatile("move %0, $tp" : "=r"(ci));
    return ci;
}
extern struct cpu_info cpu_info_primary;
extern struct cpu_info *cpu_info_list;
#define curpcb (curcpu()->ci_curpcb)
#define CPU_IS_PRIMARY(ci) ((ci) == &cpu_info_primary)
#define CPU_INFO_ITERATOR int
#define CPU_INFO_UNIT(ci) ((ci)->ci_dev ? (ci)->ci_dev->dv_unit : 0)
#define LOONGARCH_MAXCPUS 64
#ifdef MULTIPROCESSOR
#define MAXCPUS LOONGARCH_MAXCPUS
#define cpu_number() (curcpu()->ci_cpuid)
#define CPU_IS_RUNNING(ci) ((ci)->ci_flags & CPUF_RUNNING)
#define CPU_INFO_FOREACH(cii, ci) \
    for ((cii) = 0, (ci) = cpu_info_list; (ci) != NULL; (ci) = (ci)->ci_next)
extern struct cpu_info *cpu_info[MAXCPUS];
void cpu_boot_secondary_processors(void);
void cpu_unidle(struct cpu_info *);
void cpu_kick(struct cpu_info *);
#else
#define MAXCPUS 1
#define cpu_number() 0
#define CPU_IS_RUNNING(ci) 1
#define CPU_INFO_FOREACH(cii, ci) \
    for ((cii) = 0, (ci) = curcpu(); (ci) != NULL; (ci) = NULL)
#define cpu_unidle(ci) ((void)(ci))
#define cpu_kick(ci) ((void)(ci))
#endif
#ifdef MULTIPROCESSOR
void loongarch_tlb_service(void);
#ifdef DDB
void db_mp_poll(void);
#endif
static __inline void
loongarch_cpu_busy_cycle(void)
{
    struct cpu_info *ci = curcpu();
    /* A lock owner can be awaiting our synchronous shootdown while we
     * spin with CRMD.IE clear. Service only the lock-free local TLB work;
     * do not enable interrupts or dispatch arbitrary callbacks here.
     */
    if (ci->ci_tlb_request != ci->ci_tlb_done)
        loongarch_tlb_service();
#ifdef DDB
    /* DDB's polling entry can stop a CPU spinning with interrupts masked.
     * Stopped CPUs keep servicing only the lock-free TLB request path.
     */
    db_mp_poll();
#endif
    __asm__ volatile("nop" ::: "memory");
}
#define CPU_BUSY_CYCLE() loongarch_cpu_busy_cycle()
#else
#define CPU_BUSY_CYCLE() __asm__ volatile("nop" ::: "memory")
#endif
#define CLKF_USERMODE(tf) (((tf)->tf_prmd & LA_PRMD_PPLV) == 3)
#define CLKF_INTR(tf) (curcpu()->ci_idepth > 1)
#define CLKF_PC(tf) ((tf)->tf_era)
#define PROC_PC(p) ((p)->p_addr->u_pcb.pcb_tf->tf_era)
#define PROC_STACK(p) ((p)->p_addr->u_pcb.pcb_tf->tf_sp)
#define aston(p) ((p)->p_md.md_astpending = 1)
#define setsoftast() aston(curcpu()->ci_curproc)
#define signotify(p) (aston(p), cpu_unidle((p)->p_cpu))
#define clear_resched(ci) ((ci)->ci_want_resched = 0)
#define need_proftick(p) aston(p)
#define cpu_idle_enter() ((void)0)
#define cpu_idle_leave() ((void)0)
static __inline unsigned int
cpu_rnd_messybits(void)
{
    return (unsigned int)cpu_counter();
}
void need_resched(struct cpu_info *);
void proc_trampoline(void);
void dumpconf(void);
void delay(unsigned int);
#define DELAY(x) delay(x)
void fpu_save(struct proc *);
void fpu_load(struct proc *);
#endif
#ifdef MULTIPROCESSOR
#include <sys/mplock.h>
#endif
#endif
