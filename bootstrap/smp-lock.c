/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Execute pristine kern_lock.c on physical-entry CPUs, without a scheduler. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/atomic.h>
#include <sys/mutex.h>
#include <sys/mplock.h>
#include <machine/cpu.h>

/* Include the production reservation helpers. Unused device code is removed
 * by section GC; no fixture replacement of the allocator or mutex is used. */
#include "../port/sys/arch/loongarch64/loongarch64/pcie.c"
#include "../port/sys/arch/loongarch64/loongarch64/intc.c"

static struct pcie_softc msi_controller;
static struct pcie_intr_cookie full_msi[PCIE_MSI_COUNT];
static volatile unsigned int msi_owners[PCIE_MSI_COUNT];

static volatile unsigned int handler_owner;
static struct external_handler *handoff_handler;
static unsigned int handoff_token = 0x1234;
static volatile unsigned int handoff_acquired, handoff_retired, handoff_released;
static int
handler_fixture(void *arg)
{
    return *(unsigned int *)arg;
}

static void
handler_cycle(unsigned int cpu)
{
    unsigned int token = cpu + 1;
    unsigned long state;
    struct external_handler *ih, snapshot, rejected;
    do {
        state = intc_lock();
        ih = handler_reserve(32, IPL_NET, IPL_MPSAFE,
            handler_fixture, &token);
        intc_unlock(state);
        if (ih == NULL)
            CPU_BUSY_CYCLE();
    } while (ih == NULL);
    if (atomic_cas_uint(&handler_owner, 0, token) != 0)
        panic("interrupt slot concurrently reused");
    state = intc_lock();
    if (!handler_acquire(ih, &snapshot))
        panic("live interrupt handler unavailable");
    handler_retire(ih);
    if (handler_reserve(32, IPL_NET, 0, handler_fixture, &token) != NULL ||
        handler_acquire(ih, &rejected))
        panic("retiring interrupt handler reused or acquired");
    intc_unlock(state);
    /* A captured callback remains callable while its slot is retired. */
    if (snapshot.func(snapshot.arg) != token || snapshot.level != IPL_NET ||
        snapshot.flags != IPL_MPSAFE || snapshot.irq != 32)
        panic("interrupt callback snapshot changed");
    for (unsigned int spin = 0; spin < 50; spin++)
        CPU_BUSY_CYCLE();
    state = intc_lock();
    if (handler_owner != token || ih->running != 1 || !ih->retiring)
        panic("interrupt retirement state changed");
    handler_release(ih);
    atomic_store_int(&handler_owner, 0);
    handler_free(ih);
    intc_unlock(state);
    if (curcpu()->ci_cpl != IPL_NONE)
        panic("interrupt table lock leaked IPL");
}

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
        struct pcie_intr_cookie cookie = {0}, duplicate = {0};
        cookie.ih.ih_tag = duplicate.ih.ih_tag = (cpu + 1) << 20;
        handler_cycle(cpu);
        cookie.ih.ih_type = duplicate.ih.ih_type = i & 1 ? PCI_MSI : PCI_MSIX;
        if (!pcie_msi_reserve(&msi_controller, &cookie))
            panic("MSI reservation unexpectedly failed");
        unsigned int slot = cookie.irq - PCIE_MSI_FIRST;
        if (slot >= PCIE_MSI_COUNT ||
            atomic_cas_uint(&msi_owners[slot], 0, cpu + 1) != 0)
            panic("MSI slot concurrently reused");
        if (pcie_msi_reserve(&msi_controller, &duplicate))
            panic("duplicate MSI handle accepted");
        atomic_store_int(&msi_owners[slot], 0);
        pcie_msi_release(&msi_controller, &cookie);
        if (curcpu()->ci_cpl != IPL_NONE)
            panic("MSI reservation leaked IPL");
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
    if (cpu == 1) {
        /* CPU0 publishes a shootdown only after this MI mutex has put us
         * into its spin path. Hardware interrupts remain disabled. */
        mtx_enter(&mutex);
        if (curcpu()->ci_tlb_request != 1 || curcpu()->ci_tlb_done != 1 ||
            (csr_read(LA_CSR_CRMD) & LA_CRMD_IE))
            panic("mutex spin failed masked TLB service");
        mtx_leave(&mutex);
        struct external_handler snapshot;
        unsigned long state = intc_lock();
        if (!handler_acquire(handoff_handler, &snapshot))
            panic("cross-CPU callback capture");
        intc_unlock(state);
        atomic_store_int(&handoff_acquired, 1);
        while (!atomic_load_int(&handoff_retired))
            CPU_BUSY_CYCLE();
        membar_consumer();
        if (snapshot.func(snapshot.arg) != handoff_token)
            panic("retirement invalidated captured callback");
        state = intc_lock();
        if (!handoff_handler->retiring || handoff_handler->running != 1)
            panic("cross-CPU retirement state");
        handler_release(handoff_handler);
        intc_unlock(state);
        atomic_store_int(&handoff_released, 1);
    }
    worker(cpu);
}

int
probe_lock_primary(void)
{
    setup(0);
    _kernel_lock_init();
    mtx_init(&mutex, IPL_NONE);
    mtx_init(&handler_lock, IPL_HIGH);
    unsigned long state = intc_lock();
    struct external_handler *shared[4];
    unsigned int token = 1;
    for (unsigned int i = 0; i < 4; i++) {
        shared[i] = handler_reserve(2, IPL_NET, 0, handler_fixture, &token);
        if (shared[i] == NULL)
            panic("shared interrupt table capacity");
    }
    handler_retire(shared[0]);
    if (handler_reserve(2, IPL_NET, 0, handler_fixture, &token) != NULL)
        panic("retiring shared interrupt slot reused");
    handler_free(shared[0]);
    for (unsigned int i = 1; i < 4; i++) {
        handler_retire(shared[i]);
        handler_free(shared[i]);
    }
    handoff_handler = handler_reserve(33, IPL_NET, IPL_MPSAFE,
        handler_fixture, &handoff_token);
    if (handoff_handler == NULL)
        panic("cross-CPU callback reservation");
    intc_unlock(state);
    mtx_init(&msi_controller.sc_msi_lock, IPL_HIGH);
    for (unsigned int i = 0; i < PCIE_MSI_COUNT; i++) {
        full_msi[i].ih.ih_tag = i << 20;
        full_msi[i].ih.ih_type = PCI_MSIX;
        if (!pcie_msi_reserve(&msi_controller, &full_msi[i]))
            panic("MSI capacity too small");
    }
    struct pcie_intr_cookie overflow = {0};
    overflow.ih.ih_tag = PCIE_MSI_COUNT << 20;
    overflow.ih.ih_type = PCI_MSIX;
    if (pcie_msi_reserve(&msi_controller, &overflow))
        panic("MSI capacity exceeded");
    for (unsigned int i = 0; i < PCIE_MSI_COUNT; i++)
        pcie_msi_release(&msi_controller, &full_msi[i]);
    if (!mtx_enter_try(&mutex) || !mtx_owned(&mutex))
        return 0;
    mtx_leave(&mutex);
    mtx_enter(&mutex);
    membar_producer();
    atomic_store_int(&go, 1);
    unsigned int spins = 0;
    while (atomic_load_int(&cpus[1].ci_schedstate.spc_spinning) == 0 &&
        ++spins < 100000000)
        CPU_BUSY_CYCLE();
    if (spins == 100000000)
        panic("secondary did not enter MI mutex spin");
    membar_producer();
    atomic_store_long(&cpus[1].ci_tlb_request, 1);
    spins = 0;
    while (atomic_load_long(&cpus[1].ci_tlb_done) != 1 &&
        ++spins < 100000000)
        CPU_BUSY_CYCLE();
    if (spins == 100000000)
        panic("masked mutex spin blocked TLB acknowledgement");
    mtx_leave(&mutex);
    while (!atomic_load_int(&handoff_acquired))
        CPU_BUSY_CYCLE();
    state = intc_lock();
    handler_retire(handoff_handler);
    if (handoff_handler->running != 1 ||
        handler_reserve(33, IPL_NET, 0, handler_fixture, &token) != NULL)
        panic("cross-CPU active callback slot reused");
    intc_unlock(state);
    membar_producer();
    atomic_store_int(&handoff_retired, 1);
    while (!atomic_load_int(&handoff_released))
        CPU_BUSY_CYCLE();
    membar_consumer();
    state = intc_lock();
    handler_free(handoff_handler);
    intc_unlock(state);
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
    for (unsigned int slot = 0; slot < PCIE_MSI_COUNT; slot++)
        if (msi_controller.sc_msi[slot] != NULL || msi_owners[slot] != 0)
            return 0;
    for (unsigned int irq = 0; irq < 256; irq++)
        for (unsigned int i = 0; i < 4; i++)
            if (handlers[irq][i].func || handlers[irq][i].running ||
                handlers[irq][i].retiring)
                return 0;
    if (handler_owner != 0)
        return 0;
    return mutex_count == PROBE_CPUS * ROUNDS &&
        mp_count == PROBE_CPUS * ROUNDS && mutex.mtx_owner == 0 &&
        mutex_owner == 0 && mp_owner == 0 && parked != 0;
}
