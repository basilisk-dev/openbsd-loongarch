/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/exec.h>
#include <sys/proc.h>
#include <sys/ptrace.h>
#include <sys/user.h>
#include <machine/fpu.h>

int
probe_exec(void)
{
    static struct proc p;
    static struct user u;
    struct trapframe tf, expected = {0};
    struct fpreg live, output, zero = {0};
    struct exec_package pack = {0};
    int ok;
    p.p_addr = &u;
    u.u_pcb.pcb_tf = &tf;
    u.u_pcb.pcb_sp = 0x12345678;
    u.u_pcb.pcb_flags = 0x80;
    u.u_pcb.pcb_onfault = (void *)0x1234;
    memset(&tf, 0xa5, sizeof(tf));
    memset(&live, 0x5a, sizeof(live));
    live.fp_fcsr = 0;
    live.fp_fcc = FCC_MASK;
    fpu_load(&p);
    loongarch_fp_load(&live);
    pack.ep_entry = 0x40000;
    setregs(&p, &pack, 0x80007, NULL);
    expected.tf_era = expected.tf_ra = pack.ep_entry;
    expected.tf_sp = 0x80000;
    expected.tf_prmd = LA_PRMD_PPLV | LA_PRMD_PIE;
    ok = memcmp(&tf, &expected, sizeof(tf)) == 0;
    ok &= u.u_pcb.pcb_flags == 0x80 && u.u_pcb.pcb_onfault == NULL;
    ok &= u.u_pcb.pcb_sp == 0x12345678 && u.u_pcb.pcb_tf == &tf;
    ok &= curcpu()->ci_fpuproc == NULL && csr_read(LA_CSR_EUEN) == 0;
    ok &= process_read_fpregs(&p, &output) == 0;
    ok &= memcmp(&output, &zero, sizeof(output)) == 0;
    /* First FP use in the new image must not recover the old live values. */
    fpu_load(&p);
    loongarch_fp_save(&output);
    ok &= memcmp(&output, &zero, sizeof(output)) == 0;
    fpu_save(&p);
    return ok;
}
