/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Concurrent primitive test, not an OpenBSD scheduler or pmap test. */
#include <sys/param.h>
#include <sys/atomic.h>

#define ROUNDS 20000U
#define SEED 0x1234567800000000UL
#define CHECK 0xa5a55a5af0f00f0fUL
static volatile unsigned int launch, lock, finished[4], errors[4];
static volatile unsigned long contention[4];
static volatile unsigned int count32 = 0xffff0000U, bits;
static volatile unsigned long count64 = SEED;
static unsigned long protected_count, checksum = CHECK;
static unsigned int owner;

static void
worker(unsigned int cpu)
{
    for (unsigned int i = 0; i < ROUNDS; i++) {
        atomic_inc_int(&count32);
        atomic_inc_long(&count64);
        atomic_setbits_int(&bits, 1U << cpu);
        atomic_clearbits_int(&bits, 1U << cpu);
        while (atomic_cas_uint(&lock, 0, 1) != 0) {
            contention[cpu]++;
            __asm__ volatile("nop" ::: "memory");
        }
        membar_enter();
        if (owner != 0 || checksum != (protected_count ^ CHECK))
            errors[cpu]++;
        owner = cpu + 1;
        for (unsigned int spin = 0; spin < 16; spin++)
            __asm__ volatile("nop" ::: "memory");
        protected_count++;
        checksum = protected_count ^ CHECK;
        if (owner != cpu + 1)
            errors[cpu]++;
        owner = 0;
        membar_exit();
        atomic_store_int(&lock, 0);
    }
    /* Each CPU owns a different bit; nobody clears after finishing. */
    atomic_setbits_int(&bits, 1U << cpu);
    membar_producer();
    atomic_store_int(&finished[cpu], 1);
}

void
probe_atomic_secondary(unsigned int cpu)
{
    while (!atomic_load_int(&launch))
        __asm__ volatile("nop" ::: "memory");
    membar_consumer();
    worker(cpu);
}

int
probe_atomic_primary(void)
{
    unsigned long retries = 0;
    membar_producer();
    atomic_store_int(&launch, 1);
    worker(0);
    for (unsigned int cpu = 0; cpu < PROBE_CPUS; cpu++) {
        unsigned int spins;
        for (spins = 0; spins < 1000000000U; spins++) {
            if (atomic_load_int(&finished[cpu]))
                break;
            __asm__ volatile("nop" ::: "memory");
        }
        membar_consumer();
        if (spins == 1000000000U || errors[cpu])
            return 0;
        retries += contention[cpu];
    }
    return count32 == (unsigned int)(0xffff0000U + PROBE_CPUS * ROUNDS) &&
        count64 == SEED + PROBE_CPUS * ROUNDS &&
        protected_count == PROBE_CPUS * ROUNDS &&
        checksum == (protected_count ^ CHECK) && owner == 0 && lock == 0 &&
        bits == (1U << PROBE_CPUS) - 1 && retries != 0;
}
