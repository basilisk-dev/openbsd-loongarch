/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Execute pristine kern_lock.c on physical-entry CPUs, without a scheduler. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/atomic.h>
#include <sys/mutex.h>
#include <sys/mplock.h>
#include <machine/cpu.h>

#define ROUNDS 4000
const char *panicstr;
int db_active, ncpusfound = PROBE_CPUS;
static struct cpu_info cpus[4];
static struct device devices[4];
static struct mutex mutex;
static volatile unsigned int go, finished[4], errors[4], parked;
static unsigned long mutex_count, mp_count;
static unsigned int mutex_owner, mp_owner;

void
panic(const char *fmt, ...)
{
    const char *s = "SMP_START_FAILED: lock probe panic\n";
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

/* Fixture-only IPL bookkeeping: all hardware interrupts remain disabled.
 * MI mutexes raise even IPL_NONE to IPL_MPFLOOR on MP kernels.
 * This checks saved/restored priority, not interrupt masking or dispatch.
 */
int
splraise(int level)
{
    int old = curcpu()->ci_cpl;
    if (csr_read(LA_CSR_CRMD) & LA_CRMD_IE)
        panic("fixture interrupts enabled");
    if (level > old)
        curcpu()->ci_cpl = level;
    return old;
}
void
splx(int level)
{
    if (csr_read(LA_CSR_CRMD) & LA_CRMD_IE)
        panic("fixture interrupts enabled");
    curcpu()->ci_cpl = level;
}

static void
setup(unsigned int cpu)
{
    cpus[cpu].ci_self = &cpus[cpu];
    /* Deliberately sparse metadata IDs: MI locks must use ci_cpuid. This
     * fixture does not send IPIs through those synthetic hardware IDs. */
    cpus[cpu].ci_hwid = 17 + cpu * 100;
    cpus[cpu].ci_cpuid = cpu;
    devices[cpu].dv_unit = cpu;
    cpus[cpu].ci_dev = &devices[cpu];
    __asm__ volatile("move $tp, %0" :: "r"(&cpus[cpu]) : "memory");
}

static void
worker(unsigned int cpu)
{
    for (unsigned int i = 0; i < ROUNDS; i++) {
        mtx_enter(&mutex);
        if (!mtx_owned(&mutex) || mutex_owner || curcpu()->ci_cpl != IPL_MPFLOOR)
            errors[cpu]++;
        mutex_owner = cpu + 1;
        for (unsigned int spin = 0; spin < 1000; spin++) {
            if (mutex.mtx_owner & 1)
                atomic_store_int(&parked, 1);
            CPU_BUSY_CYCLE();
        }
        mutex_count++;
        if (mutex_owner != cpu + 1)
            errors[cpu]++;
        mutex_owner = 0;
        mtx_leave(&mutex);
        if (curcpu()->ci_cpl != IPL_NONE)
            errors[cpu]++;

        __mp_lock(&kernel_lock);
        __mp_lock(&kernel_lock);
        if (!__mp_lock_held(&kernel_lock, curcpu()) || mp_owner ||
            kernel_lock.mpl_cpus[cpu].mplc_depth != 2)
            errors[cpu]++;
        mp_owner = cpu + 1;
        mp_count++;
        mp_owner = 0;
        if ((i & 63) == 0) {
            int depth = __mp_release_all(&kernel_lock);
            if (depth != 2 || __mp_lock_held(&kernel_lock, curcpu()))
                errors[cpu]++;
            __mp_acquire_count(&kernel_lock, depth);
        }
        __mp_unlock(&kernel_lock);
        if (!__mp_lock_held(&kernel_lock, curcpu()))
            errors[cpu]++;
        __mp_unlock(&kernel_lock);
        if (__mp_lock_held(&kernel_lock, curcpu()) ||
            curcpu()->ci_schedstate.spc_spinning != 0)
            errors[cpu]++;
    }
    membar_producer();
    atomic_store_int(&finished[cpu], 1);
}

void
probe_lock_secondary(unsigned int cpu)
{
    setup(cpu);
    while (!atomic_load_int(&go))
        CPU_BUSY_CYCLE();
    membar_consumer();
    worker(cpu);
}

int
probe_lock_primary(void)
{
    setup(0);
    _kernel_lock_init();
    mtx_init(&mutex, IPL_NONE);
    if (!mtx_enter_try(&mutex) || !mtx_owned(&mutex))
        return 0;
    mtx_leave(&mutex);
    membar_producer();
    atomic_store_int(&go, 1);
    worker(0);
    for (unsigned int cpu = 0; cpu < PROBE_CPUS; cpu++) {
        unsigned int spins;
        for (spins = 0; spins < 1000000000U; spins++) {
            if (atomic_load_int(&finished[cpu]))
                break;
            CPU_BUSY_CYCLE();
        }
        membar_consumer();
        if (spins == 1000000000U || errors[cpu])
            return 0;
    }
    return mutex_count == PROBE_CPUS * ROUNDS &&
        mp_count == PROBE_CPUS * ROUNDS && mutex.mtx_owner == 0 &&
        mutex_owner == 0 && mp_owner == 0 && parked != 0;
}
