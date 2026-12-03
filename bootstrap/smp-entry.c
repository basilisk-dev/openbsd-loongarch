/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Test kernel secondary entry with mapped code, stacks and per-CPU state. */
#include <sys/param.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>
#include <machine/cpu.h>
#include <machine/ipi.h>
#include <machine/secondary.h>
#include <machine/tlb.h>
#include <machine/pmap_lock.h>

#define HIGH 0xffff800000000000UL
static struct cpu_info cpus[4];
static struct loongarch_secondary records[4];
static unsigned char stacks[4][16384] __aligned(16);
static unsigned long tables[4][512] __aligned(4096);
struct pmap kernel_pmap_;
static struct pmap switch_maps[2];
static unsigned long switch_tables[2][4][512] __aligned(4096);
#define SWITCH_VA 0x600000UL
#define IPI_SWITCH_TEST (1U << 14)
static volatile unsigned int switch_command, switch_done[4];

static void
switch_check(unsigned int command)
{
    unsigned int which = command % 3;
    pmap_t pm = which == 2 ? pmap_kernel() : &switch_maps[which];
    pmap_switch(pm);
    if (curcpu()->ci_curpm != pm || csr_read(LA_CSR_PGDL) !=
        (which == 2 ? 0 : pm->pm_rootpa) ||
        (csr_read(LA_CSR_ASID) & 0x3ff) != 0)
        panic("pmap switch hardware or published root");
    if (which != 2 && *(volatile unsigned long *)SWITCH_VA !=
        (which == 0 ? 0x1111222233334444UL : 0xaaaabbbbccccddddUL))
        panic("stale user translation after pmap switch");
}

static volatile unsigned int ready[4], replies[4], requests[4];
static unsigned long data_leaf[512] __aligned(4096);
static unsigned long data_pages[2][512] __aligned(4096);
static volatile unsigned long expected_value;
static volatile unsigned int shootdown_done[4];
#define DATA_VA (HIGH | 0x600000UL)
#define IPI_CODE_TEST (1U << 8)
#define IPI_TIMER_TEST (1U << 10)
#define IPI_IOCSR_TEST (1U << 11)
#define IPI_EIO_ACK_TEST (1U << 13)
static volatile unsigned int eio_reg, eio_bit, eio_remote, eio_sequence, eio_done;
#define IOCSR_SCRATCH 0x1038
static volatile unsigned int iocsr_value, iocsr_done[4];
static unsigned int
scratch_read(unsigned int reg)
{
    unsigned int value;
    __asm__ volatile("iocsrrd.w %0, %1" : "=r"(value) : "r"(reg) : "memory");
    return value;
}
static volatile unsigned int timer_ticks[4];
static volatile unsigned int expected_code;
static unsigned int code_buffer[2] __aligned(64);
extern const unsigned int code_one[], code_two[];
__asm__(".text\n.balign 4\n"
    "code_one: addi.d $a0, $zero, 1\n jirl $zero, $ra, 0\n"
    "code_two: addi.d $a0, $zero, 2\n jirl $zero, $ra, 0\n");
#define IPI_SHOOTDOWN_TEST (1U << 7)
static unsigned int locked_count;
static volatile unsigned int wake_requests[4], wake_replies[4];
static volatile unsigned int idle_pending_checked[4];
void cpu_idle_cycle(void);
extern void loongarch_exception(void);
extern char __bss_end[];

_Static_assert(sizeof(struct loongarch_secondary) == 48, "record size");
_Static_assert(__builtin_offsetof(struct loongarch_secondary, entry) == SECONDARY_ENTRY, "entry offset");

static void
putstr(const char *s)
{
    /* Early setup runs direct; all CPU callbacks run in paging mode. */
    unsigned long address = 0x1fe001e0UL;
    if (csr_read(LA_CSR_CRMD) & LA_CRMD_PG)
        address |= 0x9000000000000000UL;
    volatile unsigned char *uart = (void *)address;
    while (*s) {
        while (!(uart[5] & 0x20))
            ;
        uart[0] = *s++;
    }
}

static void
puthex(unsigned long value)
{
    char hex[18];
    for (unsigned int n = 0; n < 16; n++)
        hex[n] = "0123456789abcdef"[(value >> (60 - n * 4)) & 15];
    hex[16] = ' '; hex[17] = 0;
    putstr(hex);
}

void
panic(const char *fmt, ...)
{
    intr_disable();
    putstr("SMP_START_FAILED: "); putstr(fmt); putstr("\n");
    unsigned int status, enabled;
    __asm__ volatile("iocsrrd.w %0, %1" : "=r"(status) : "r"(0x1000) : "memory");
    __asm__ volatile("iocsrrd.w %0, %1" : "=r"(enabled) : "r"(0x1004) : "memory");
    putstr("IPI_FAILURE status/enabled/estat/ecfg: ");
    puthex(status); puthex(enabled);
    puthex(csr_read(LA_CSR_ESTAT)); puthex(csr_read(LA_CSR_ECFG));
    putstr("\n");
    unsigned long address = 0x100e001cUL;
    if (csr_read(LA_CSR_CRMD) & LA_CRMD_PG)
        address |= 0x9000000000000000UL;
    *(volatile unsigned char *)address = 0x34;
    for (;;)
        __asm__ volatile("idle 0");
}
void softintr_dispatch(int si) { panic("unexpected soft interrupt"); }
void loongarch_user_return(struct trapframe *tf) { panic("unexpected user return"); }
void
loongarch_trap(struct trapframe *tf)
{
    if ((tf->tf_estat >> LA_ESTAT_ECODE_SHIFT) & LA_ESTAT_ECODE_MASK) {
        unsigned long values[] = {tf->tf_estat, tf->tf_era, tf->tf_badv};
        for (unsigned int i = 0; i < 3; i++) {
            char hex[18];
            for (unsigned int n = 0; n < 16; n++)
                hex[n] = "0123456789abcdef"[(values[i] >> (60 - n * 4)) & 15];
            hex[16] = ' '; hex[17] = 0;
            putstr(hex);
        }
        panic("mapped secondary exception");
    }
    curcpu()->ci_idepth++;
    loongarch_cpu_intr(tf);
    curcpu()->ci_idepth--;
}

static void
locked_shootdowns(void)
{
    for (unsigned int i = 0; i < 16; i++) {
        unsigned long outer = loongarch_pmap_lock();
        unsigned long inner = loongarch_pmap_lock();
        if (curcpu()->ci_pmap_depth != 2 ||
            (csr_read(LA_CSR_CRMD) & LA_CRMD_IE))
            panic("pmap lock nesting");
        locked_count++;
        loongarch_pmap_invalidate();
        loongarch_pmap_unlock(inner);
        if (curcpu()->ci_pmap_depth != 1 ||
            (csr_read(LA_CSR_CRMD) & LA_CRMD_IE))
            panic("pmap inner unlock");
        loongarch_pmap_unlock(outer);
        if (curcpu()->ci_pmap_depth != 0 ||
            (csr_read(LA_CSR_CRMD) & LA_CRMD_IE) != (outer & LA_CRMD_IE))
            panic("pmap outer unlock");
    }
}

static void
timer_callback(void *arg, struct trapframe *tf)
{
    struct cpu_info *ci = curcpu();
    if (arg != ci || ci->ci_cpl != IPL_CLOCK || ci->ci_idepth != 1 ||
        (tf->tf_era & HIGH) != HIGH)
        panic("per-CPU timer context");
    if (++timer_ticks[ci->ci_hwid] == 4)
        csr_write(LA_CSR_TCFG, 0);
    csr_write(LA_CSR_TICLR, LA_TICLR_CLR);
}

static void
start_timer(void)
{
    unsigned long ratio = cpucfg(5);
    unsigned long frequency, ticks;
    if (!(ratio >> 16) || !(ratio & 0xffff))
        panic("per-CPU timer frequency");
    frequency = (unsigned long)cpucfg(4) * (ratio & 0xffff) / (ratio >> 16);
    ticks = (frequency / 1000 + 3) & ~3UL;
    if (ticks < 4 || ticks > 0xfffffffcUL)
        panic("per-CPU timer interval");
    loongarch_cpu_intr_establish(11, IPL_CLOCK, timer_callback, curcpu());
    csr_write(LA_CSR_TICLR, LA_TICLR_CLR);
    csr_write(LA_CSR_TCFG, ticks | LA_TCFG_EN | LA_TCFG_PERIODIC);
}

static void
callback(void *arg, unsigned int pending, struct trapframe *tf)
{
    struct cpu_info *ci = curcpu();
    unsigned int cpu = ci->ci_hwid;
    if (arg != ci || ci->ci_cpl != IPL_IPI || ci->ci_idepth != 1)
        panic("mapped IPI context");
    if (pending & LOONGARCH_IPI_TLB) {
        loongarch_tlb_service();
        pending &= ~LOONGARCH_IPI_TLB;
    }
    if (pending & IPI_SHOOTDOWN_TEST) {
        struct cpu_info *targets[PROBE_CPUS];
        for (unsigned int i = 0; i < PROBE_CPUS; i++)
            targets[i] = &cpus[i];
        for (unsigned int i = 0; i < 16; i++)
            loongarch_tlb_shootdown(targets, PROBE_CPUS);
        locked_shootdowns();
        __asm__ volatile("dbar 0" ::: "memory");
        shootdown_done[cpu] = 1;
        pending &= ~IPI_SHOOTDOWN_TEST;
    }
    if (pending & IPI_SWITCH_TEST) {
        unsigned int command = switch_command;
        switch_check(command);
        __asm__ volatile("dbar 0" ::: "memory");
        switch_done[cpu] = command;
        pending &= ~IPI_SWITCH_TEST;
    }
    if (pending & IPI_EIO_ACK_TEST) {
        if (scratch_read(eio_reg) != 0)
            panic("unexpected AP external interrupt");
        loongarch_iocsr_write32(eio_remote ? 0 : cpu, eio_reg, eio_bit);
        __asm__ volatile("dbar 0" ::: "memory");
        eio_done = eio_sequence;
        pending &= ~IPI_EIO_ACK_TEST;
    }
    if (pending & IPI_IOCSR_TEST) {
        unsigned int value = iocsr_value;
        if (scratch_read(IOCSR_SCRATCH) != value ||
            scratch_read(IOCSR_SCRATCH + 4) != ~value)
            panic("remote IOCSR destination or word mask");
        loongarch_iocsr_write32(0, IOCSR_SCRATCH, ~value);
        loongarch_iocsr_write32(0, IOCSR_SCRATCH + 4, value);
        __asm__ volatile("dbar 0" ::: "memory");
        iocsr_done[cpu] = value;
        pending &= ~IPI_IOCSR_TEST;
    }
    if (pending & IPI_TIMER_TEST) {
        start_timer();
        pending &= ~IPI_TIMER_TEST;
    }
    if (pending & IPI_CODE_TEST) {
        if (((unsigned long (*)(void))code_buffer)() != expected_code)
            panic("stale remote instruction");
        loongarch_ipi_send(0, 1U << cpu);
        pending &= ~IPI_CODE_TEST;
    }
    pending &= ~LOONGARCH_IPI_WAKE;
    if (!pending)
        return;
    if (cpu) {
        if ((tf->tf_era & HIGH) != HIGH || pending != (1U << 5))
            panic("mapped IPI frame");
        if (*(volatile unsigned long *)DATA_VA != expected_value)
            panic("stale remote mapping");
        requests[cpu]++;
        loongarch_ipi_send(0, 1U << cpu);
    } else {
        for (unsigned int i = 1; i < PROBE_CPUS; i++)
            if (pending & (1U << i))
                replies[i]++;
    }
}

static void
secondary(struct cpu_info *ci)
{
    unsigned int cpu = ci->ci_hwid;
    unsigned long sp;
    __asm__ volatile("move %0, $sp" : "=r"(sp));
    if (cpu == 0 || cpu >= PROBE_CPUS || ci != curcpu() || ci->ci_self != ci ||
        ci != &cpus[cpu] || ((unsigned long)ci & HIGH) != HIGH ||
        sp < (unsigned long)&stacks[cpu][0] || sp >= (unsigned long)&stacks[cpu][16384] ||
        csr_read(LA_CSR_PGDH) != records[cpu].pgdh ||
        csr_read(LA_CSR_PGDL) != 0 || csr_read(LA_CSR_DMW0) != 0 ||
        csr_read(LA_CSR_KSAVE1) != (unsigned long)ci ||
        csr_read(LA_CSR_EENTRY) != records[cpu].exception ||
        (csr_read(LA_CSR_CRMD) & (LA_CRMD_IE | LA_CRMD_DA | LA_CRMD_PG)) != LA_CRMD_PG)
        panic("secondary mapped entry state");
    if (csr_read(LA_CSR_TLBRENTRY) != records[cpu].refill)
        panic("secondary TLBRENTRY");
    if (csr_read(LA_CSR_DMW1) != 0x9000000000000011UL)
        panic("secondary DMW1");
    if (csr_read(LA_CSR_DMW2) != 0x8000000000000001UL)
        panic("secondary DMW2");
    if (csr_read(LA_CSR_DMW3) != 0)
        panic("secondary DMW3");
    /* Upper ASID CSR bits report implemented width; only low ten are ID. */
    if ((csr_read(LA_CSR_ASID) & 0x3ff) != 0)
        panic("secondary ASID");
    if (csr_read(LA_CSR_STLBPS) != 12)
        panic("secondary STLBPS");
    if (csr_read(LA_CSR_EUEN) != 0)
        panic("secondary EUEN");
    if (csr_read(LA_CSR_TCFG) != 0)
        panic("secondary TCFG");
    if (csr_read(LA_CSR_ECFG) != 0)
        panic("secondary ECFG");
    /* No timer or IPI handler is enabled yet: sleeping here cannot be
     * rescued by an unrelated interrupt. Check every scheduler work gate
     * and the caller's interrupt-state contract before publishing ready.
     */
    splx(IPL_NONE);
    for (unsigned int gate = 0; gate < 2; gate++) {
        ci->ci_schedstate.spc_whichqs = gate == 0 ? 1U << 31 : 0;
        ci->ci_want_resched = 1;
        ci->ci_ipending = gate == 1 ? 1 : 0;
        cpu_idle_cycle();
        if (!(csr_read(LA_CSR_CRMD) & LA_CRMD_IE))
            panic("pending-work idle returned with interrupts disabled");
        intr_disable();
    }
    ci->ci_schedstate.spc_whichqs = 0;
    ci->ci_want_resched = 0;
    ci->ci_ipending = 0;
    idle_pending_checked[cpu] = 1;
    splhigh();
    loongarch_ipi_init((1U << 5) | LOONGARCH_IPI_TLB | IPI_SHOOTDOWN_TEST |
        IPI_CODE_TEST | IPI_TIMER_TEST | IPI_IOCSR_TEST | IPI_EIO_ACK_TEST |
        IPI_SWITCH_TEST |
        LOONGARCH_IPI_WAKE,
        callback, ci);
    loongarch_pmap_cpu_register();
    __asm__ volatile("dbar 0" ::: "memory");
    ready[cpu] = cpu;
    splx(IPL_NONE);
    intr_enable();
    for (;;) {
        cpu_idle_cycle();
        intr_disable();
        if (wake_requests[cpu] != wake_replies[cpu]) {
            ci->ci_schedstate.spc_whichqs = 0;
            ci->ci_want_resched = 0;
            __asm__ volatile("dbar 0" ::: "memory");
            wake_replies[cpu] = wake_requests[cpu];
        }
        intr_enable();
    }
}

/* No external CPU handler is registered in this probe: pending HWI1 stays
 * masked in ECFG while IPIs remain deliverable. Exercise all MSI banks.
 */
static void
remote_eio_ack(unsigned int cpu, unsigned int bit, int remote)
{
    eio_bit = bit;
    eio_remote = remote;
    eio_sequence++;
    loongarch_ipi_send(cpu, IPI_EIO_ACK_TEST);
    unsigned int spins = 0;
    while (eio_done != eio_sequence && ++spins < 100000000)
        CPU_BUSY_CYCLE();
    __asm__ volatile("dbar 0" ::: "memory");
    if (eio_done != eio_sequence)
        panic("remote EIO acknowledgement timeout");
}

static void
test_remote_eio(void)
{
    unsigned long misc;
    if (csr_read(LA_CSR_ECFG) & (1U << 3))
        panic("external input unexpectedly enabled");
    for (unsigned int bank = 0; bank < 8; bank++) {
        loongarch_iocsr_write32(0, 0x1600 + bank * 4, 0);
        loongarch_iocsr_write32(0, 0x1800 + bank * 4, ~0U);
    }
    loongarch_iocsr_write32(0, 0x14c0, 0x02020202);
    loongarch_iocsr_write32(0, 0x14c4, 0x02020202);
    __asm__ volatile("iocsrrd.d %0, %1" : "=r"(misc) : "r"(0x420UL));
    misc |= 1UL << 48;
    __asm__ volatile("iocsrwr.d %0, %1" :: "r"(misc), "r"(0x420UL) : "memory");
    for (unsigned int bank = 1; bank < 8; bank++) {
        unsigned int mask = 0x80000002U;
        eio_reg = 0x1800 + bank * 4;
        loongarch_iocsr_write32(0, 0x1c00 + bank * 32, 0x01010101);
        loongarch_iocsr_write32(0, 0x1c00 + bank * 32 + 28, 0x01010101);
        loongarch_iocsr_write32(0, 0x1600 + bank * 4, mask);
        for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++) {
            volatile unsigned int *doorbell = (void *)0x900000002ff00000UL;
            *doorbell = bank * 32 + 1;
            *doorbell = bank * 32 + 31;
            __asm__ volatile("dbar 0" ::: "memory");
            if (scratch_read(eio_reg) != mask ||
                !(csr_read(LA_CSR_ESTAT) & (1U << 3)))
                panic("MSI doorbell pending bits or CPU input");
            remote_eio_ack(cpu, mask, 0);
            if (scratch_read(eio_reg) != mask)
                panic("AP local acknowledgement changed CPU0");
            remote_eio_ack(cpu, 2, 1);
            if (scratch_read(eio_reg) != 0x80000000U ||
                !(csr_read(LA_CSR_ESTAT) & (1U << 3)))
                panic("remote acknowledgement lost unrelated pending bit");
            remote_eio_ack(cpu, 0x80000000U, 1);
            if (scratch_read(eio_reg) != 0 ||
                (csr_read(LA_CSR_ESTAT) & (1U << 3)))
                panic("remote acknowledgement left pending bit or CPU input");
        }
        loongarch_iocsr_write32(0, 0x1600 + bank * 4, 0);
    }
    putstr("SMP_EIO_ACK_OK: AP acknowledges CPU0 MSI banks, preserves other pending bits\n");
}

static void
primary(struct cpu_info *ci)
{
    unsigned long sp;
    __asm__ volatile("move %0, $sp" : "=r"(sp));
    if (ci != curcpu() || ci != &cpus[0] || ci->ci_self != ci ||
        ((unsigned long)ci & HIGH) != HIGH || csr_read(LA_CSR_DMW0) != 0 ||
        sp < (unsigned long)stacks[0] || sp >= (unsigned long)&stacks[0][16384])
        panic("primary mapped entry");
    loongarch_ipi_init(((1U << PROBE_CPUS) - 2) | LOONGARCH_IPI_TLB,
        callback, &cpus[0]);
    loongarch_pmap_cpu_register();
    intr_enable();
    /* Reverse startup order separates software indexes from hardware IDs. */
    for (unsigned int cpu = PROBE_CPUS - 1; cpu > 0; cpu--) {
        for (unsigned int retry = 0; ready[cpu] != cpu && retry < 100000; retry++) {
            loongarch_ipi_boot_arg(cpu, (unsigned long)loongarch_secondary_entry & ~HIGH,
                (unsigned long)&records[cpu] & ~HIGH);
            for (volatile unsigned int delay = 0; delay < 1000; delay++)
                ;
        }
        if (ready[cpu] != cpu)
            panic("mapped startup timeout");
    }
    if (cpus[0].ci_cpuid != 0)
        panic("primary software CPU index");
    for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++)
        if (cpus[cpu].ci_cpuid != PROBE_CPUS - cpu)
            panic("secondary software CPU index");
    for (unsigned int round = 1; round <= 32; round++) {
        for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++) {
            unsigned int value = (round & 1 ? 0x805a0000U : 0x7fa50000U) |
                (round << 8) | cpu;
            iocsr_value = value;
            loongarch_iocsr_write32(cpu, IOCSR_SCRATCH, value);
            loongarch_iocsr_write32(cpu, IOCSR_SCRATCH + 4, ~value);
            loongarch_ipi_send(cpu, IPI_IOCSR_TEST);
            unsigned int spins = 0;
            while (iocsr_done[cpu] != value && ++spins < 100000000)
                CPU_BUSY_CYCLE();
            __asm__ volatile("dbar 0" ::: "memory");
            if (iocsr_done[cpu] != value ||
                scratch_read(IOCSR_SCRATCH) != ~value ||
                scratch_read(IOCSR_SCRATCH + 4) != value)
                panic("remote IOCSR reply");
        }
    }
    putstr("SMP_IOCSR_OK: full-word remote writes in both directions\n");
    test_remote_eio();
    /* The scheduler may switch while a pmap mutator holds its lock and
     * needs sched_lock. Prove the remote switch does not wait for our lock.
     */
    unsigned long held_state = loongarch_pmap_lock();
    switch_command = 1002;
    loongarch_ipi_send(1, IPI_SWITCH_TEST);
    unsigned int switch_spins = 0;
    while (switch_done[1] != 1002 && ++switch_spins < 100000000)
        CPU_BUSY_CYCLE();
    __asm__ volatile("dbar 0" ::: "memory");
    if (switch_done[1] != 1002 ||
        !loongarch_pmap_remote_active(&switch_maps[0]))
        panic("address-space switch waited for global pmap lock");
    loongarch_pmap_unlock(held_state);
    putstr("SMP_SWITCH_LOCK_OK: remote root switch while pmap lock is held\n");
    /* Every CPU repeatedly uses the same low VA in two different roots.
     * No process fixture substitutes for the production PGDL/ASID switch.
     * Inspect the registry under its lock only after AP acknowledgement.
     */
    for (unsigned int round = 1; round <= 129; round++) {
        switch_command = round;
        for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++)
            loongarch_ipi_send(cpu, IPI_SWITCH_TEST);
        switch_check(round);
        for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++) {
            unsigned int spins = 0;
            while (switch_done[cpu] != round && ++spins < 100000000)
                CPU_BUSY_CYCLE();
            __asm__ volatile("dbar 0" ::: "memory");
            if (switch_done[cpu] != round)
                panic("remote pmap switch timeout");
        }
        unsigned long state = loongarch_pmap_lock();
        for (unsigned int which = 0; which < 2; which++)
            if (loongarch_pmap_remote_active(&switch_maps[which]) !=
                (round % 3 == which))
                panic("remote pmap active registry mismatch");
        loongarch_pmap_invalidate();
        loongarch_pmap_unlock(state);
    }
    /* Leave every CPU on the kernel root, then prove a local-only user
     * does not count as a remote user in the destruction predicate. */
    switch_command = 131;
    for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++)
        loongarch_ipi_send(cpu, IPI_SWITCH_TEST);
    for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++) {
        unsigned int spins = 0;
        while (switch_done[cpu] != 131 && ++spins < 100000000)
            CPU_BUSY_CYCLE();
        __asm__ volatile("dbar 0" ::: "memory");
        if (switch_done[cpu] != 131)
            panic("remote pmap deactivation timeout");
    }
    switch_check(0);
    unsigned long switch_state = loongarch_pmap_lock();
    if (loongarch_pmap_remote_active(&switch_maps[0]) ||
        loongarch_pmap_remote_active(&switch_maps[1]))
        panic("local pmap incorrectly counted as remote");
    loongarch_pmap_unlock(switch_state);
    switch_check(2);
    putstr("SMP_PMAP_SWITCH_OK: user roots, local TLB flush and remote activity\n");

    struct cpu_info *targets[PROBE_CPUS];
    for (unsigned int cpu = 0; cpu < PROBE_CPUS; cpu++)
        targets[cpu] = &cpus[cpu];
    for (unsigned int round = 1; round <= 128; round++) {
        /* The preceding round loaded this VA on every secondary. */
        unsigned long state = loongarch_pmap_lock();
        unsigned int page = round & 1;
        data_leaf[0] = ((unsigned long)data_pages[page] & ~HIGH) | 0x53;
        expected_value = data_pages[page][0];
        loongarch_pmap_invalidate();
        loongarch_pmap_unlock(state);
        for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++)
            loongarch_ipi_send(cpu, 1U << 5);
        for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++) {
            unsigned int retry;
            for (retry = 0; replies[cpu] < round && retry < 10000000; retry++)
                CPU_BUSY_CYCLE();
            __asm__ volatile("dbar 0" ::: "memory");
            if (replies[cpu] != round || requests[cpu] != round)
                panic("mapped IPI timeout");
        }
    }
    /* All CPUs issue requests concurrently, including from IPI context.
     * The primitive must service incoming work while waiting for its lock.
     */
    for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++)
        loongarch_ipi_send(cpu, IPI_SHOOTDOWN_TEST);
    for (unsigned int i = 0; i < 16; i++)
        loongarch_tlb_shootdown(targets, PROBE_CPUS);
    locked_shootdowns();
    for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++) {
        unsigned int retry;
        for (retry = 0; !shootdown_done[cpu] && retry < 10000000; retry++)
            CPU_BUSY_CYCLE();
        if (!shootdown_done[cpu])
            panic("concurrent shootdown timeout");
    }
    __asm__ volatile("dbar 0" ::: "memory");
    /* Replace code already executed remotely, without changing mappings.
     * Check acknowledgements as well as returned instructions: coherent
     * emulation or hardware must not hide a missing remote synchronization.
     */
    for (unsigned int round = 1; round <= 128; round++) {
        unsigned long done[PROBE_CPUS];
        const unsigned int *source = (const unsigned int *)(HIGH |
            (unsigned long)((round & 1) ? code_one : code_two));
        expected_code = (round & 1) ? 1 : 2;
        for (unsigned int cpu = 0; cpu < PROBE_CPUS; cpu++)
            done[cpu] = cpus[cpu].ci_tlb_done;
        code_buffer[0] = source[0];
        code_buffer[1] = source[1];
        pmap_proc_iflush(NULL, (vaddr_t)code_buffer, sizeof(code_buffer));
        for (unsigned int cpu = 0; cpu < PROBE_CPUS; cpu++)
            if (cpus[cpu].ci_tlb_done != done[cpu] + 1)
                panic("missing instruction synchronization acknowledgement");
        if (((unsigned long (*)(void))code_buffer)() != expected_code)
            panic("stale local instruction");
        for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++)
            loongarch_ipi_send(cpu, IPI_CODE_TEST);
        for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++) {
            unsigned long spins = 0;
            while (replies[cpu] != 128 + round && ++spins < 100000000)
                __asm__ volatile("dbar 0" ::: "memory");
            if (replies[cpu] != 128 + round) {
                putstr("IFLUSH_TIMEOUT cpu/round/replies/request/done: ");
                puthex(cpu); puthex(round); puthex(replies[cpu]);
                puthex(cpus[cpu].ci_tlb_request); puthex(cpus[cpu].ci_tlb_done);
                panic("remote instruction timeout");
            }
        }
    }
    putstr("SMP_IFLUSH_OK: remote code replacement and acknowledgements\n");
    for (unsigned int round = 1; round <= 128; round++) {
        for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++) {
            wake_requests[cpu] = round;
            cpus[cpu].ci_want_resched = 1;
            cpus[cpu].ci_schedstate.spc_whichqs = 1;
            loongarch_cpu_wake(&cpus[cpu]);
        }
        for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++) {
            unsigned long spins = 0;
            while (wake_replies[cpu] != round && ++spins < 100000000)
                __asm__ volatile("dbar 0" ::: "memory");
            if (wake_replies[cpu] != round)
                panic("idle wakeup timeout");
        }
    }
    for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++)
        if (idle_pending_checked[cpu] != 1)
            panic("missing pending-work idle check");
    putstr("SMP_IDLE_PENDING_OK: run queue and software interrupt gates\n");
    putstr("SMP_WAKE_OK: remote work and idle wakeups\n");
    if (locked_count != PROBE_CPUS * 16)
        panic("pmap lock protected count");
    putstr("SMP_PMAP_LOCK_OK: nested locking and shootdowns under contention\n");
    putstr("SMP_PMAP_SYNC_OK: registered CPUs and broadcast invalidation\n");
    putstr("SMP_SHOOTDOWN_OK: remote remapping and concurrent senders\n");
    /* Run timers after IPI tests: timer wakeups must not hide lost IPIs. */
    for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++)
        loongarch_ipi_send(cpu, IPI_TIMER_TEST);
    start_timer();
    for (unsigned int cpu = 0; cpu < PROBE_CPUS; cpu++) {
        unsigned long spins = 0;
        while (timer_ticks[cpu] < 4 && ++spins < 100000000)
            CPU_BUSY_CYCLE();
        if (timer_ticks[cpu] != 4)
            panic("per-CPU timer timeout");
    }
    putstr("SMP_TIMER_OK: four local timer interrupts on every CPU\n");
    intr_disable();
    for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++)
        putstr("SMP_ENTRY_CPU_OK: mapped stack, cpu_info and IPI exceptions\n");
    putstr("SMP_START_OK: hardware startup probe only\n");
    *(volatile unsigned char *)0x90000000100e001cUL = 0x34;
}

void
probe_main(void)
{
    if ((unsigned long)__bss_end >= 0x400000)
        panic("probe exceeds mapped fixture");
    tables[0][256] = (unsigned long)tables[1];
    tables[1][0] = (unsigned long)tables[2];
    tables[2][1] = (unsigned long)tables[3];
    for (unsigned int i = 0; i < 512; i++)
        tables[3][i] = (0x200000UL + i * 4096) | 0x53;
    tables[2][3] = (unsigned long)data_leaf;
    data_pages[0][0] = 0x1111222233334444UL;
    data_pages[1][0] = 0xaaaabbbbccccddddUL;
    data_leaf[0] = (unsigned long)data_pages[0] | 0x53;
    expected_value = data_pages[0][0];
    for (unsigned int which = 0; which < 2; which++) {
        switch_tables[which][0][0] = (unsigned long)switch_tables[which][1];
        switch_tables[which][1][0] = (unsigned long)switch_tables[which][2];
        switch_tables[which][2][3] = (unsigned long)switch_tables[which][3];
        switch_tables[which][3][0] = (unsigned long)data_pages[which] | 0x53;
        switch_maps[which].pm_rootpa = (unsigned long)switch_tables[which][0];
        switch_maps[which].pm_root = (void *)(HIGH |
            (unsigned long)switch_tables[which][0]);
        switch_maps[which].pm_refs = 1;
    }

    for (unsigned int cpu = 0; cpu < PROBE_CPUS; cpu++) {
        cpus[cpu].ci_curpm = (void *)(HIGH | (unsigned long)&kernel_pmap_);
        cpus[cpu].ci_hwid = cpu;
        cpus[cpu].ci_self = (void *)(HIGH | (unsigned long)&cpus[cpu]);
        records[cpu] = (struct loongarch_secondary){
            (unsigned long)tables[0], (unsigned long)loongarch_tlb_refill,
            HIGH | (unsigned long)loongarch_exception,
            HIGH | (unsigned long)&stacks[cpu][16384],
            HIGH | (unsigned long)&cpus[cpu],
            HIGH | (unsigned long)(cpu ? secondary : primary)
        };
    }
    /* Publish CPU0's record too, then enter the same mapped trampoline.
     * Its startup bit is consumed when the mapped callback initializes IPIs.
     */
    loongarch_ipi_boot_arg(0, (unsigned long)loongarch_secondary_entry,
        (unsigned long)&records[0]);
    loongarch_secondary_entry();
    panic("primary entry returned");
}
