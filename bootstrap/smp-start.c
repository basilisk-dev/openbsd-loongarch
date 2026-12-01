/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Hardware startup probe only: no OpenBSD scheduler or SMP pmap is running. */
#if PROBE_CPUS < 2 || PROBE_CPUS > 4
#error "The startup probe has stacks for two to four CPUs"
#endif
typedef unsigned long u64;
static volatile unsigned int ready[4], done[4];
extern void probe_secondary_entry(void);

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
static void
mailwrite(u64 value)
{
    __asm__ volatile("iocsrwr.d %0, %1" :: "r"(value), "r"(0x1048UL) : "memory");
}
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
    iowrite(0x1040, 0x80000000U | cpu << 16 | bit);
}

void
probe_secondary(unsigned int cpu)
{
    if (cpu == 0 || cpu >= PROBE_CPUS)
        return;
    iowrite(0x100c, ~0U);
    iowrite(0x1004, 1U << 5);
    u64 mask = 1UL << 12;
    __asm__ volatile("csrxchg %0, %1, 0x4" : "+r"(mask) : "r"(mask) : "memory");
    barrier();
    ready[cpu] = cpu;
    while (!(ioread(0x1000) & (1U << 5)))
        __asm__ volatile("idle 0" ::: "memory");
    /* A final startup retry can leave bit 0 pending after ROM handoff. */
    iowrite(0x100c, ~0U);
    if (ioread(0x1000) != 0)
        return;
    barrier();
    done[cpu] = cpu;
    barrier();
    send(0, 6);
}

void
probe_main(void)
{
    u64 entry = (u64)probe_secondary_entry;
    iowrite(0x100c, ~0U);
    iowrite(0x1004, 1U << 6);
    for (unsigned int cpu = 1; cpu < PROBE_CPUS; cpu++) {
        /* Retry until the ROM has cleared its mailbox and entered its wait.
         * High word precedes the low word observed by the ROM wait loop. */
        for (unsigned int retry = 0; ready[cpu] != cpu && retry < 100000; retry++) {
            mailwrite((entry & 0xffffffff00000000UL) | 0x80000004UL | (u64)cpu << 16);
            mailwrite((entry << 32) | 0x80000000UL | (u64)cpu << 16);
            barrier();
            send(cpu, 0);
            for (volatile unsigned int delay = 0; delay < 1000; delay++)
                ;
        }
        if (ready[cpu] != cpu) {
            puts("SMP_START_FAILED: secondary mailbox timeout\n");
            return;
        }
        barrier();
        send(cpu, 5);
        unsigned int retry;
        for (retry = 0; retry < 10000000 && !(ioread(0x1000) & (1U << 6)); retry++)
            ;
        barrier();
        if (retry == 10000000 || done[cpu] != cpu) {
            puts("SMP_START_FAILED: IPI response timeout\n");
            return;
        }
        iowrite(0x100c, 1U << 6);
        if (ioread(0x1000) & (1U << 6)) {
            puts("SMP_START_FAILED: IPI clear\n");
            return;
        }
        puts("SMP_CPU_OK: mailbox entry and bidirectional IPI\n");
    }
    puts("SMP_START_OK: hardware startup probe only\n");
    barrier();
    *(volatile unsigned char *)0x100e001cUL = 0x34;
}
