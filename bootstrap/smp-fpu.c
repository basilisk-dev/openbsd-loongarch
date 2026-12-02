/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Real kernel FPU routines; explicit handoff replaces the unfinished scheduler. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/atomic.h>
#include <sys/proc.h>
#include <sys/user.h>
#include <machine/fpu.h>

#define ROUNDS 512
static struct cpu_info cpus[PROBE_CPUS];
static struct proc migrating, local[PROBE_CPUS];
static struct user shared_user, local_users[PROBE_CPUS];
static volatile unsigned int go, turn, finished[PROBE_CPUS];

void
panic(const char *fmt, ...)
{
    const char *s = "SMP_START_FAILED: FPU probe panic\n";
    volatile unsigned char *uart = (void *)0x1fe001e0UL;
    intr_disable();
    while (*s) {
        while (!(uart[5] & 0x20))
            ;
        uart[0] = *s++;
    }
    while (*fmt) {
        while (!(uart[5] & 0x20))
            ;
        uart[0] = *fmt++;
    }
    *(volatile unsigned char *)0x100e001cUL = 0x34;
    for (;;)
        __asm__ volatile("idle 0");
}

static void
pattern(struct fpreg *regs, unsigned int seed)
{
    memset(regs, 0, sizeof(*regs));
    for (unsigned int i = 0; i < 32; i++) {
        regs->fp_f[i] = 0x7ff8000000000000UL ^ ((unsigned long)seed << 24) ^ i;
        for (unsigned int lane = 0; lane < 3; lane++)
            if ((cpucfg(2) & LA_CPUCFG2_LASX) ||
                (lane == 0 && (cpucfg(2) & LA_CPUCFG2_LSX)))
                regs->fp_upper[i][lane] = 0xfeed000000000000UL |
                    ((unsigned long)seed << 24) | (i << 8) | lane;
    }
    regs->fp_fcc = seed & 1 ? 0x0001000100010001UL : 0x0100010001000100UL;
    regs->fp_fcsr = (seed & 3) << 8; /* rounding mode, exceptions disabled */
}

static void
worker(unsigned int cpu)
{
    struct fpreg expected, actual, private;
    cpus[cpu].ci_self = &cpus[cpu];
    cpus[cpu].ci_cpuid = cpu;
    cpus[cpu].ci_hwid = cpu;
    __asm__ volatile("move $tp, %0" :: "r"(&cpus[cpu]) : "memory");
    local[cpu].p_addr = &local_users[cpu];
    while (!atomic_load_int(&go))
        CPU_BUSY_CYCLE();
    membar_consumer();
    for (unsigned int round = 0; round < ROUNDS; round++) {
        unsigned int step = round * PROBE_CPUS + cpu;
        /* Every CPU has unrelated live state before receiving the process. */
        fpu_load(&local[cpu]);
        pattern(&private, 0x10000 + step);
        loongarch_fp_load(&private);
        while (atomic_load_int(&turn) != step)
            CPU_BUSY_CYCLE();
        membar_consumer();
        fpu_load(&migrating);
        if (memcmp(&local_users[cpu].u_pcb.pcb_fpstate, &private,
            sizeof(private)) != 0)
            panic("private FP owner corrupted");
        pattern(&expected, step + 1);
        loongarch_fp_save(&actual);
        if (memcmp(&actual, &expected, sizeof(actual)) != 0)
            panic("migrated FP state corrupted");
        pattern(&expected, step + 2);
        loongarch_fp_load(&expected);
        /* Same save-before-publication contract as cpu_switchto(). */
        fpu_save(&migrating);
        if (curcpu()->ci_fpuproc != NULL || csr_read(LA_CSR_EUEN) != 0 ||
            memcmp(&shared_user.u_pcb.pcb_fpstate, &expected, sizeof(expected)))
            panic("FP ownership not relinquished");
        membar_producer();
        atomic_store_int(&turn, step + 1);
    }
    membar_producer();
    atomic_store_int(&finished[cpu], 1);
}

void
probe_fpu_secondary(unsigned int cpu)
{
    worker(cpu);
}

int
probe_fpu_primary(void)
{
    migrating.p_addr = &shared_user;
    shared_user.u_pcb.pcb_flags = PCB_FPU;
    pattern(&shared_user.u_pcb.pcb_fpstate, 1);
    membar_producer();
    atomic_store_int(&go, 1);
    worker(0);
    for (unsigned int cpu = 0; cpu < PROBE_CPUS; cpu++)
        while (!atomic_load_int(&finished[cpu]))
            CPU_BUSY_CYCLE();
    membar_consumer();
    return turn == ROUNDS * PROBE_CPUS;
}
