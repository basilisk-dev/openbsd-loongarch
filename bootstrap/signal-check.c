/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <sys/user.h>
#include <machine/fpu.h>
#include <machine/vmparam.h>

int
probe_signal_context(void)
{
    static struct proc p;
    static struct user u;
    struct trapframe tf, original, expected;
    struct sigcontext sc, bad;
    struct fpreg live, output, zero = {0};
    struct pcb before;
    int ok = 1;

    p.p_addr = &u;
    u.u_pcb.pcb_tf = &tf;
    u.u_pcb.pcb_flags = 0x80;
    for (int i = 0; i < 32; i++)
        tf.tf_r[i] = 0x123400 + i * 16;
    tf.tf_era = 0x40000;
    tf.tf_prmd = LA_PRMD_PPLV | LA_PRMD_PIE;
    tf.tf_estat = 0x1234;
    tf.tf_badv = 0x5678;
    original = tf;
    memset(&live, 0x5a, sizeof(live));
    live.fp_fcsr = 0;
    live.fp_fcc = FCC_MASK;
    live.fp_pad = 0;
    fpu_load(&p);
    loongarch_fp_load(&live);
    loongarch_save_sigcontext(&p, &sc);
    ok &= sc.sc_flags == SC_FPU && sc.sc_regs[0] == 0;
    ok &= sc.sc_pc == tf.tf_era;
    for (int i = 1; i < 32; i++)
        ok &= sc.sc_regs[i] == tf.tf_r[i];
    ok &= memcmp(sc.sc_f, live.fp_f, sizeof(sc.sc_f)) == 0;
    ok &= memcmp(sc.sc_upper, live.fp_upper, sizeof(sc.sc_upper)) == 0;
    ok &= sc.sc_fcc == FCC_MASK && sc.sc_fcsr == 0;
    ok &= curcpu()->ci_fpuproc == NULL && csr_read(LA_CSR_EUEN) == 0;

    /* Rejected state must leave even the live FPU ownership unchanged. */
    fpu_load(&p);
    before = u.u_pcb;
    for (int i = 0; i < 6; i++) {
        bad = sc;
        switch (i) {
        case 0: bad.sc_pc |= 1; break;
        case 1: bad.sc_pc = VM_MAXUSER_ADDRESS; break;
        case 2: bad.sc_regs[3] = VM_MAXUSER_ADDRESS; break;
        case 3: bad.sc_flags |= 2; break;
        case 4: bad.sc_fcc |= 2; break;
        case 5: bad.sc_fcsr |= 0x80000000; break;
        }
        ok &= loongarch_restore_sigcontext(&p, &bad) == EINVAL;
        ok &= memcmp(&tf, &original, sizeof(tf)) == 0;
        ok &= memcmp(&u.u_pcb, &before, sizeof(before)) == 0;
        ok &= curcpu()->ci_fpuproc == &p;
    }
    /* A handler may change every FP register; sigreturn restores the saved set. */
    loongarch_fp_load(&zero);
    memset(&tf, 0xa5, sizeof(tf));
    sc.sc_regs[0] = ~0UL;
    ok &= loongarch_restore_sigcontext(&p, &sc) == 0;
    expected = original;
    expected.tf_r[0] = 0;
    expected.tf_estat = expected.tf_badv = 0;
    ok &= memcmp(&tf, &expected, sizeof(tf)) == 0;
    ok &= curcpu()->ci_fpuproc == NULL && csr_read(LA_CSR_EUEN) == 0;
    fpu_load(&p);
    loongarch_fp_save(&output);
    ok &= memcmp(&output, &live, sizeof(output)) == 0;
    /* No-FP context discards any state created inside the handler. */
    sc.sc_flags = 0;
    ok &= loongarch_restore_sigcontext(&p, &sc) == 0;
    ok &= u.u_pcb.pcb_flags == 0x80;
    fpu_load(&p);
    loongarch_fp_save(&output);
    ok &= memcmp(&output, &zero, sizeof(output)) == 0;
    fpu_save(&p);
    return ok;
}
