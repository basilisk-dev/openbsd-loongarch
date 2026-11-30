/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <sys/ptrace.h>
#include <sys/user.h>
#include <machine/fpu.h>

/* Called with the MMU probe's private CPU installed in tp. */
int
probe_fpu(void)
{
    static struct proc procs[2];
    static struct user users[2];
    struct fpreg input[2], output, zero = {0};
    unsigned long euen = csr_read(LA_CSR_EUEN);
    int ok = 1;
    for (unsigned int n = 0; n < 2; n++) {
        procs[n].p_addr = &users[n];
        for (unsigned int i = 0; i < 32; i++)
            input[n].fp_f[i] = 0x7ff8000000000000UL ^ ((n + 1UL) << 48) ^ i;
        input[n].fp_fcc = n ? 0x0001000100010001UL : 0x0100010001000100UL;
        input[n].fp_fcsr = n ? 0x1010300 : 0x2020100;
        input[n].fp_pad = 0;
    }
    fpu_load(&procs[0]);
    loongarch_fp_save(&output);
    ok &= memcmp(&output, &zero, sizeof(output)) == 0;
    for (unsigned int n = 0; n < 2; n++)
        ok &= process_write_fpregs(&procs[n], &input[n]) == 0;
    fpu_load(&procs[0]);
    loongarch_fp_save(&output);
    ok &= memcmp(&output, &input[0], sizeof(output)) == 0;
    /* Modify live registers, then force ownership transfer to another process. */
    loongarch_fp_load(&input[1]);
    fpu_load(&procs[1]);
    ok &= memcmp(&users[0].u_pcb.pcb_fpstate, &input[1], sizeof(output)) == 0;
    ok &= curcpu()->ci_fpuproc == &procs[1];
    loongarch_fp_save(&output);
    ok &= memcmp(&output, &input[1], sizeof(output)) == 0;
    ok &= process_read_fpregs(&procs[1], &output) == 0;
    ok &= curcpu()->ci_fpuproc == NULL && csr_read(LA_CSR_EUEN) == 0;
    input[0].fp_fcsr |= 0x80000000U;
    ok &= process_write_fpregs(&procs[0], &input[0]) == EINVAL;
    input[0].fp_fcsr &= FCSR_MASK;
    input[0].fp_fcc |= 2;
    ok &= process_write_fpregs(&procs[0], &input[0]) == EINVAL;
    ok &= memcmp(&users[0].u_pcb.pcb_fpstate, &input[1], sizeof(output)) == 0;
    csr_write(LA_CSR_EUEN, euen);
    return ok;
}
