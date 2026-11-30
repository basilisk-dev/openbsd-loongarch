/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/cpu.h>

static unsigned int events[8], nevents;
static int passed, reposted;
static const int softipl[NSOFTINTR] = { IPL_SOFTCLOCK, IPL_SOFTNET, IPL_SOFTTTY };

/* Probe dispatcher records the MD delivery contract; no MI queues here. */
void
softintr_dispatch(int si)
{
    int old;
    passed &= curcpu()->ci_cpl == softipl[si];
    if (nevents < nitems(events))
        events[nevents++] = si;
    else
        passed = 0;
    if (si == SOFTINTR_NET && !reposted) {
        reposted = 1;
        old = splhigh();
        softintr(SOFTINTR_NET);
        splx(old); /* same-level work must wait until this handler returns */
        passed &= nevents == 2;
    }
}

int
probe_intr(void)
{
    struct cpu_info *ci = curcpu();
    unsigned long ecfg = csr_read(LA_CSR_ECFG), mode = csr_read(LA_CSR_CRMD);
    int old = ci->ci_cpl;
    passed = 1;
    loongarch_intr_enable(2, IPL_NET);
    loongarch_intr_enable(11, IPL_CLOCK);
    passed &= (csr_read(LA_CSR_ECFG) & 0x1fff) == ((1U << 2) | (1U << 11));
    passed &= splvm() == IPL_NONE;
    passed &= (csr_read(LA_CSR_ECFG) & 0x1fff) == (1U << 11);
    passed &= splbio() == IPL_VM && ci->ci_cpl == IPL_VM;
    passed &= splhigh() == IPL_VM;
    passed &= (csr_read(LA_CSR_ECFG) & 0x1fff) == 0;
    softintr(SOFTINTR_CLOCK);
    softintr(SOFTINTR_NET);
    softintr(SOFTINTR_TTY);
    softintr(SOFTINTR_TTY); /* coalesce repeated posts */
    passed &= nevents == 0;
    passed &= spllower(IPL_SOFTNET) == IPL_HIGH;
    passed &= nevents == 1 && events[0] == SOFTINTR_TTY;
    passed &= ci->ci_ipending == 3;
    spl0();
    passed &= nevents == 4 && events[1] == SOFTINTR_NET;
    passed &= events[2] == SOFTINTR_NET && events[3] == SOFTINTR_CLOCK;
    passed &= ci->ci_ipending == 0 && ci->ci_cpl == IPL_NONE;
    loongarch_intr_disable(2);
    passed &= (csr_read(LA_CSR_ECFG) & 0x1fff) == (1U << 11);
    loongarch_intr_disable(11);
    passed &= (csr_read(LA_CSR_ECFG) & 0x1fff) == 0;
    passed &= (csr_read(LA_CSR_CRMD) & LA_CRMD_IE) == (mode & LA_CRMD_IE);
    splx(old);
    csr_write(LA_CSR_ECFG, ecfg);
    return passed;
}
