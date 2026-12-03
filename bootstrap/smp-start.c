/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Hardware startup probe only: no OpenBSD scheduler or SMP pmap is running. */
#if PROBE_CPUS < 2 || PROBE_CPUS > 4
#error "The startup probe has stacks for two to four CPUs"
#endif
#ifdef PROBE_IRQ
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/cpu.h>
#include <machine/ipi.h>
#endif
typedef unsigned long u64;
static volatile unsigned int ready[4], done[4], entered[4];
extern void probe_secondary_entry(void);
#ifdef PROBE_FPU
extern void probe_fpu_secondary(unsigned int);
extern int probe_fpu_primary(void);
#endif
#ifdef PROBE_LOCK
extern void probe_lock_secondary(unsigned int);
extern int probe_lock_primary(void);
#endif
#ifdef PROBE_ATOMIC
extern void probe_atomic_secondary(unsigned int);
extern int probe_atomic_primary(void);
#endif

#ifndef PROBE_IRQ
static unsigned int
ioread(unsigned int reg)
{
    unsigned int value;
    __asm__ volatile("iocsrrd.w %0, %1" : "=r"(value) : "r"(reg) : "memory");
    return value;
}
static void
iowrite(unsigned int reg, unsigned int value)
{
    __asm__ volatile("iocsrwr.w %0, %1" :: "r"(value), "r"(reg) : "memory");
}
#endif
#ifndef PROBE_IRQ
static void
mailwrite(u64 value)
{
    __asm__ volatile("iocsrwr.d %0, %1" :: "r"(value), "r"(0x1048UL) : "memory");
}
#endif
static void
barrier(void)
{
    __asm__ volatile("dbar 0" ::: "memory");
}
static void
puts(const char *s)
{
    volatile unsigned char *uart = (void *)0x1fe001e0UL;
    while (*s) {
        while (!(uart[5] & 0x20))
            ;
        uart[0] = *s++;
    }
}
static void
send(unsigned int cpu, unsigned int bit)
{
#ifdef PROBE_IRQ
    loongarch_ipi_send(cpu, 1U << bit);
#else
    iowrite(0x1040, 0x80000000U | cpu << 16 | bit);
#endif
}

#ifndef PROBE_IRQ
static void
startup_send(unsigned int cpu)
{
    /* Remote CORE_CLEAR through ANY_SEND: retry with a fresh bit-0 edge.
     * Re-setting an already pending wakeup can leave the ROM in IDLE.
     * Do not clear the request/reply bits used after secondary entry.
     */
    u64 clear = (1UL << 32) | 0x8000100cUL | (u64)cpu << 16;
    __asm__ volatile("iocsrwr.d %0, %1" ::
        "r"(clear), "r"(0x1158UL) : "memory");
    barrier();
    send(cpu, 0);
}
#endif

static void
hex(unsigned int value)
{
    char text[10];
    for (unsigned int i = 0; i < 8; i++)
        text[i] = "0123456789abcdef"[(value >> (28 - 4*i)) & 15];
    text[8] = ' ';
    text[9] = 0;
    puts(text);
}

#ifdef PROBE_IRQ
static struct cpu_info cpus[4];
static volatile unsigned int replies[4], irq_passed[4];
static volatile unsigned int irq_errors[4];
static volatile unsigned int high_reason[4];
extern void loongarch_exception(void);

__attribute__((noreturn)) void
panic(const char *fmt, ...)
{
    intr_disable();
    puts("SMP_START_FAILED: panic: ");
    puts(fmt);
    puts("\n");
    barrier();
    *(volatile unsigned char *)0x100e001cUL = 0x34;
    for (;;)
        __asm__ volatile("idle 0");
}
void softintr_dispatch(int si) { panic("unexpected soft interrupt"); }
void loongarch_user_return(struct trapframe *tf) { panic("unexpected user return"); }

void
loongarch_trap(struct trapframe *tf)
{
    if ((tf->tf_estat & LA_ESTAT_ECODE_MASK << LA_ESTAT_ECODE_SHIFT) != 0)
        panic("unexpected exception");
    curcpu()->ci_idepth++;
    loongarch_cpu_intr(tf);
    curcpu()->ci_idepth--;
}

static void
ipi_callback(void *arg, unsigned int pending, struct trapframe *tf)
{
    unsigned int cpu = curcpu()->ci_hwid;
    unsigned int expected = cpu ? (1U << 5) | (1U << 31) : (1U << PROBE_CPUS) - 2;
    unsigned int errors = (arg != &cpus[cpu]) |
        (curcpu()->ci_idepth != 1) << 1 |
        (curcpu()->ci_cpl != IPL_IPI) << 2 |
        ((csr_read(LA_CSR_CRMD) & LA_CRMD_IE) == 0) << 3 |
        ((csr_read(LA_CSR_ECFG) & (1UL << 12)) != 0) << 4 |
        ((tf->tf_estat & (1UL << 12)) == 0) << 5 |
        ((pending & ~(expected | 1U)) != 0) << 6;
    irq_errors[cpu] |= errors;
    irq_passed[cpu] &= errors == 0;
    /* A startup retry can assert bit 0 while the ROM's all-bits enable mask
     * is still installed. Changing the enable mask need not lower that IRQ.
     * Acknowledge the stale wakeup without inventing a request/reply. */
    if (!(pending & expected))
        return;
    if (cpu) {
        if (pending & (1U << 5))
            done[cpu]++;
        if (pending & (1U << 31))
            high_reason[cpu] = 1;
        barrier();
        send(0, cpu);
    } else {
        for (unsigned int i = 1; i < PROBE_CPUS; i++)
            if (pending & (1U << i))
                replies[i]++;
    }
}

static void
irq_setup(unsigned int cpu)
{
    struct cpu_info *ci = &cpus[cpu];
    intr_disable();
    ci->ci_self = ci;
    ci->ci_hwid = cpu;
    ci->ci_cpl = IPL_NONE;
    irq_passed[cpu] = 1;
    __asm__ volatile("move $tp, %0" :: "r"(ci) : "memory");
    csr_write(LA_CSR_KSAVE0, 0);
    csr_write(LA_CSR_KSAVE1, (u64)ci);
    csr_write(LA_CSR_EENTRY, (u64)loongarch_exception);
    csr_write(LA_CSR_ECFG, 0);
    loongarch_ipi_init(cpu ? (1U << 5) | (1U << 31) : (1U << PROBE_CPUS) - 2,
        ipi_callback, ci);
    intr_enable();
}
#endif

void
probe_secondary(unsigned int cpu)
{
    if (cpu == 0 || cpu >= PROBE_CPUS)
        return;
#ifdef PROBE_IRQ
    entered[cpu] = 1;
    barrier();
    irq_setup(cpu);
    entered[cpu] = 2;
    barrier();
    ready[cpu] = cpu;
    for (;;)
        __asm__ volatile("idle 0" ::: "memory");
#else
    iowrite(0x100c, ~0U);
    iowrite(0x1004, 1U << 5);
    u64 mask = 1UL << 12;
    __asm__ volatile("csrxchg %0, %1, 0x4" : "+r"(mask) : "r"(mask) : "memory");
    barrier();
    ready[cpu] = cpu;
    /* This is a polling test with interrupts disabled. Exercise idle wakeup
     * in PROBE_IRQ, where an exception handler can consume the pending IPI.
     */
    while (!(ioread(0x1000) & (1U << 5)))
        __asm__ volatile("nop" ::: "memory");
    /* A final startup retry can leave bit 0 pending after ROM handoff. */
    iowrite(0x100c, ~0U);
    if (ioread(0x1000) != 0)
        return;
    barrier();
    done[cpu] = cpu;
    barrier();
    send(0, 6);
#ifdef PROBE_FPU
    probe_fpu_secondary(cpu);
#endif
#ifdef PROBE_LOCK
    probe_lock_secondary(cpu);
#endif
#ifdef PROBE_ATOMIC
    probe_atomic_secondary(cpu);
#endif
#endif
}

void
probe_main(void)
{
    u64 entry = (u64)probe_secondary_entry;
#ifdef PROBE_IRQ
    irq_setup(0);
#else
    iowrite(0x100c, ~0U);
    iowrite(0x1004, 1U << 6);
#endif
    for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++) {
        /* Retry until the ROM has cleared its mailbox and entered its wait.
         * High word precedes the low word observed by the ROM wait loop. */
        for (unsigned int retry = 0; ready[cpu] != cpu && retry < 100000; retry++) {
#ifdef PROBE_IRQ
            loongarch_ipi_boot(cpu, entry);
#else
            mailwrite((entry & 0xffffffff00000000UL) | 0x80000004UL | (u64)cpu << 16);
            mailwrite((entry << 32) | 0x80000000UL | (u64)cpu << 16);
            barrier();
            startup_send(cpu);
#endif
            for (volatile unsigned int delay = 0; delay < 1000; delay++)
                ;
        }
        if (ready[cpu] != cpu) {
            puts("SMP_START_FAILED: secondary mailbox timeout; cpu entered ready: ");
            hex(cpu); hex(entered[cpu]); hex(ready[cpu]); puts("\n");
            return;
        }
#ifndef PROBE_IRQ
        barrier();
        send(cpu, 5);
        unsigned int retry;
        for (retry = 0; retry < 10000000 && !(ioread(0x1000) & (1U << 6)); retry++)
            ;
        barrier();
        if (retry == 10000000 || done[cpu] != cpu) {
            puts("SMP_START_FAILED: IPI response timeout; cpu done pending: ");
            hex(cpu); hex(done[cpu]); hex(ioread(0x1000)); puts("\n");
            return;
        }
        iowrite(0x100c, 1U << 6);
        if (ioread(0x1000) & (1U << 6)) {
            puts("SMP_START_FAILED: IPI clear\n");
            return;
        }
        puts("SMP_CPU_OK: mailbox entry and bidirectional IPI\n");
#endif
    }
#ifdef PROBE_IRQ
    for (unsigned int round = 1; round <= 128; round++) {
        for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++)
            send(cpu, 5);
        for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++) {
            unsigned int retry;
            for (retry = 0; retry < 10000000 && replies[cpu] < round; retry++)
                CPU_BUSY_CYCLE();
            barrier();
            if (retry == 10000000 || replies[cpu] != round ||
                done[cpu] != round || !irq_passed[cpu] || !irq_passed[0]) {
                intr_disable();
                puts("IPI_DETAIL: cpu round replies done retry errors-local errors-primary: ");
                hex(cpu); hex(round); hex(replies[cpu]); hex(done[cpu]);
                hex(retry); hex(irq_errors[cpu]); hex(irq_errors[0]); puts("\n");
                panic("IPI dispatch count or context");
            }
        }
    }
    for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++) {
        send(cpu, 31);
        unsigned int retry;
        for (retry = 0; retry < 10000000 && replies[cpu] < 129; retry++)
            CPU_BUSY_CYCLE();
        barrier();
        if (replies[cpu] != 129 || !high_reason[cpu] || done[cpu] != 128 ||
            !irq_passed[cpu] || !irq_passed[0])
            panic("IPI high reason delivery");
    }
    puts("SMP_IPI_DRIVER_OK: per-CPU callbacks and reason bit 31\n");
    intr_disable();
    if (curcpu()->ci_idepth != 0 || curcpu()->ci_cpl != IPL_NONE)
        panic("IPI return context");
    for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++)
        puts("SMP_IRQ_CPU_OK: 128 IPI request/reply rounds through exception dispatch\n");
#endif
#ifdef PROBE_ATOMIC
    if (!probe_atomic_primary()) {
        puts("SMP_START_FAILED: concurrent atomic invariants\n");
        return;
    }
    puts("SMP_ATOMIC_OK: 20000 iterations per CPU, counters and lock invariants\n");
#endif
#ifdef PROBE_LOCK
    if (!probe_lock_primary()) {
        puts("SMP_START_FAILED: upstream lock invariants\n");
        return;
    }
    puts("SMP_LOCK_OK: upstream mutex parking and recursive MP lock\n");
    puts("SMP_LOCK_TLB_OK: masked MI mutex wait services TLB requests\n");
    puts("SMP_INTC_TABLE_OK: callback snapshots and deferred slot reuse under contention\n");
    puts("SMP_MSI_RESERVE_OK: capacity, duplicates and concurrent slot reuse\n");
#endif
#ifdef PROBE_FPU
    if (!probe_fpu_primary()) {
        puts("SMP_START_FAILED: FPU migration invariants\n");
        return;
    }
    puts("SMP_FPU_OK: eager save and cross-CPU scalar/vector state transfer\n");
#endif
    puts("SMP_START_OK: hardware startup probe only\n");
    barrier();
    *(volatile unsigned char *)0x100e001cUL = 0x34;
}
