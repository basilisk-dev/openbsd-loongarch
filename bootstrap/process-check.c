/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/proc.h>
#include <sys/ptrace.h>
#include <sys/user.h>
#include <machine/reg.h>
#include <machine/vmparam.h>

int
probe_process_regs(void)
{
    static struct proc p;
    static struct user u;
    static struct trapframe tf;
    struct reg input, output;
    p.p_addr = &u;
    u.u_pcb.pcb_tf = &tf;
    tf.tf_prmd = 3 | LA_PRMD_PIE;
    tf.tf_estat = 0x12340000;
    for (unsigned int i = 0; i < 32; i++)
        input.r_regs[i] = 0x8000000000000000ULL + i;
    input.r_pc = 0x10000;
    if (process_write_regs(&p, &input) || process_read_regs(&p, &output))
        return 0;
    if (output.r_regs[0] || output.r_pc != input.r_pc ||
        tf.tf_prmd != (3 | LA_PRMD_PIE) || tf.tf_estat != 0x12340000)
        return 0;
    for (unsigned int i = 1; i < 32; i++)
        if (output.r_regs[i] != input.r_regs[i])
            return 0;
    input.r_pc = VM_MAXUSER_ADDRESS;
    if (process_write_regs(&p, &input) != EINVAL || tf.tf_era != 0x10000)
        return 0;
    if (process_set_pc(&p, (caddr_t)0x10002) != EINVAL ||
        process_set_pc(&p, (caddr_t)0) != EINVAL ||
        process_set_pc(&p, (caddr_t)0x20000) != 0 || tf.tf_era != 0x20000)
        return 0;
    return 1;
}
