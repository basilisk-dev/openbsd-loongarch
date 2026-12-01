/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/cpu.h>
#include <machine/timer.h>

volatile unsigned long probe_cpu_intr_active;
static volatile unsigned long delivered;
static volatile int passed;
static struct cpu_info other_cpu;

static void
timer_callback(void *arg, struct trapframe *tf)
{
    passed &= arg == (void *)&delivered;
    passed &= curcpu()->ci_cpl == IPL_CLOCK && curcpu()->ci_idepth == 1;
    passed &= (csr_read(LA_CSR_CRMD) & LA_CRMD_IE) != 0;
    passed &= (csr_read(LA_CSR_ECFG) & LA_ESTAT_TIMER) == 0;
    passed &= (tf->tf_estat & LA_ESTAT_TIMER) != 0;
    csr_write(LA_CSR_TCFG, 0);
    csr_write(LA_CSR_TICLR, LA_TICLR_CLR);
    delivered++;
}

int
probe_cpu_intr(void)
{
    unsigned long ecfg = csr_read(LA_CSR_ECFG);
    unsigned long state = intr_disable();
    unsigned long start;
    int oldipl = curcpu()->ci_cpl;
    passed = 1;
    loongarch_timer_init();
    passed &= loongarch_timer_frequency > 0;
    passed &= loongarch_timer_ticks(0) == 4;
    passed &= loongarch_timer_ticks(~0ULL) == loongarch_timer_max_ticks;
    passed &= (loongarch_timer_ticks(12345) & 3) == 0;
    start = cpu_counter();
    delay(100);
    passed &= cpu_counter() - start >= (loongarch_timer_frequency + 9999) / 10000;
    probe_cpu_intr_active = 1;
    csr_write(LA_CSR_TICLR, LA_TICLR_CLR);
    loongarch_cpu_intr_establish(11, IPL_CLOCK, timer_callback, (void *)&delivered);
    /* Registration on a distinct CPU context must neither collide with nor
     * remove this CPU's timer callback. Keep interrupts disabled throughout
     * the temporary tp change; actual timer delivery below tests the original
     * callback after removing the other context's registration. */
    struct cpu_info *original_cpu = curcpu();
    unsigned long original_ecfg = csr_read(LA_CSR_ECFG);
    other_cpu.ci_self = &other_cpu;
    other_cpu.ci_cpl = IPL_HIGH;
    __asm__ volatile("move $tp, %0" :: "r"(&other_cpu) : "memory");
    loongarch_cpu_intr_establish(11, IPL_CLOCK, timer_callback, NULL);
    loongarch_cpu_intr_disestablish(11);
    __asm__ volatile("move $tp, %0" :: "r"(original_cpu) : "memory");
    csr_write(LA_CSR_ECFG, original_ecfg);
    splhigh();
    loongarch_timer_rearm(NULL, 1000000);
    intr_enable();
    start = cpu_counter();
    while (!(csr_read(LA_CSR_ESTAT) & LA_ESTAT_TIMER) &&
        cpu_counter() - start < 100000000UL)
        CPU_BUSY_CYCLE();
    passed &= (csr_read(LA_CSR_ESTAT) & LA_ESTAT_TIMER) != 0;
    passed &= delivered == 0; /* pending, but masked by IPL_HIGH */
    spl0();
    start = cpu_counter();
    while (delivered == 0 && cpu_counter() - start < 100000000UL)
        CPU_BUSY_CYCLE();
    intr_disable();
    passed &= delivered == 1;
    passed &= curcpu()->ci_idepth == 0 && curcpu()->ci_cpl == IPL_NONE;
    /* Queued work must bypass IDLE even with no timer armed. */
    curcpu()->ci_schedstate.spc_whichqs = 1;
    cpu_idle_cycle();
    passed &= (csr_read(LA_CSR_CRMD) & LA_CRMD_IE) != 0;
    curcpu()->ci_schedstate.spc_whichqs = 0;
    intr_disable();
    loongarch_timer_rearm(NULL, 1000000);
    cpu_idle_cycle();
    passed &= delivered == 2;
    passed &= (csr_read(LA_CSR_CRMD) & LA_CRMD_IE) != 0;
    intr_disable();
    /* Force the enable-before-IDLE race: delivery consumes the pending
     * one-shot timer, so an incorrect return to IDLE hangs this test. */
    loongarch_timer_trigger(NULL);
    start = cpu_counter();
    while (!(csr_read(LA_CSR_ESTAT) & LA_ESTAT_TIMER) &&
        cpu_counter() - start < 100000000UL)
        CPU_BUSY_CYCLE();
    passed &= (csr_read(LA_CSR_ESTAT) & LA_ESTAT_TIMER) != 0;
    cpu_idle_cycle();
    passed &= delivered == 3;
    passed &= (csr_read(LA_CSR_CRMD) & LA_CRMD_IE) != 0;
    intr_disable();
    loongarch_cpu_intr_disestablish(11);
    csr_write(LA_CSR_TCFG, 0);
    csr_write(LA_CSR_TICLR, LA_TICLR_CLR);
    splx(oldipl);
    probe_cpu_intr_active = 0;
    csr_write(LA_CSR_ECFG, ecfg);
    intr_restore(state);
    return passed;
}
