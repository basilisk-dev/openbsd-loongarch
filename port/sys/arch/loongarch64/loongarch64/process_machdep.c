/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/proc.h>
#include <sys/ptrace.h>
#include <sys/user.h>
#include <machine/frame.h>
#include <machine/reg.h>
#include <machine/vmparam.h>

#ifdef PTRACE
static int
valid_pc(uint64_t pc)
{
    return pc >= VM_MIN_ADDRESS && pc < VM_MAXUSER_ADDRESS && (pc & 3) == 0;
}
#endif

int
process_read_regs(struct proc *p, struct reg *regs)
{
    struct trapframe *tf = p->p_addr->u_pcb.pcb_tf;
    regs->r_regs[0] = 0;
    for (unsigned int i = 1; i < 32; i++)
        regs->r_regs[i] = tf->tf_r[i];
    regs->r_pc = tf->tf_era;
    return 0;
}

#ifdef PTRACE
int
process_write_regs(struct proc *p, struct reg *regs)
{
    struct trapframe *tf = p->p_addr->u_pcb.pcb_tf;
    if (!valid_pc(regs->r_pc))
        return EINVAL;
    tf->tf_r[0] = 0;
    for (unsigned int i = 1; i < 32; i++)
        tf->tf_r[i] = regs->r_regs[i];
    tf->tf_era = regs->r_pc;
    /* PRMD and exception status are kernel-owned, never supplied by ptrace. */
    return 0;
}

int
process_set_pc(struct proc *p, caddr_t addr)
{
    if (!valid_pc((uint64_t)addr))
        return EINVAL;
    p->p_addr->u_pcb.pcb_tf->tf_era = (register_t)addr;
    return 0;
}
#endif
