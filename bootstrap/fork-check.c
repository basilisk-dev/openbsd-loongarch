/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <sys/user.h>
#include <uvm/uvm_extern.h>
#include <machine/fpu.h>

/* The probe checks construction only. It has no MI scheduler lock or SMR. */
void
proc_trampoline_mi(void)
{
    panic("probe must not enter the MI process trampoline");
}

static void
fork_callback(void *arg)
{
    (void)arg;
    panic("probe must not execute the fork callback");
}

int
probe_fork(void)
{
    static unsigned char child_space[USPACE] __aligned(16);
    static struct user parent_user;
    static struct proc parent, child;
    static struct vmspace vm;
    struct trapframe parent_tf = {0}, *tf;
    struct switchframe *sf;
    struct fpreg live = {0};
    struct proc *saved_proc = curcpu()->ci_curproc;
    int ok;

    parent.p_addr = &parent_user;
    parent.p_vmspace = &vm;
    child.p_addr = (struct user *)child_space;
    child.p_vmspace = &vm;
    vm.vm_map.pmap = pmap_kernel();
    parent_user.u_pcb.pcb_tf = &parent_tf;
    parent_user.u_pcb.pcb_onfault = (void *)0x1234;
    for (unsigned int i = 0; i < 32; i++)
        parent_tf.tf_r[i] = 0x1000 + i;
    parent_tf.tf_era = 0x40000;
    parent_tf.tf_prmd = ~0UL;
    parent_tf.tf_estat = ~0UL;
    parent_tf.tf_badv = ~0UL;
    curcpu()->ci_curproc = &parent;
    fpu_load(&parent);
    live.fp_f[7] = 0x1234567890abcdefUL;
    live.fp_upper[7][0] = 0xdeadbeef01234567UL;
    live.fp_upper[31][2] = 0xabcdef0123456789UL;
    live.fp_fcc = 0x0100010001000100UL;
    loongarch_fp_load(&live);
    cpu_fork(&parent, &child, (void *)0x81007, (void *)0xabc00,
        fork_callback, &child);
    tf = child.p_addr->u_pcb.pcb_tf;
    sf = (struct switchframe *)child.p_addr->u_pcb.pcb_sp;
    ok = (void *)(tf + 1) == child_space + USPACE;
    ok &= sf + 1 == (struct switchframe *)tf;
    ok &= ((vaddr_t)sf & STACKALIGNBYTES) == 0;
    ok &= tf->tf_sp == 0x81000 && tf->tf_tp == 0xabc00;
    ok &= tf->tf_a0 == 0 && tf->tf_a1 == 0 && tf->tf_r[0] == 0;
    ok &= tf->tf_era == 0x40000 && tf->tf_r[31] == parent_tf.tf_r[31];
    ok &= tf->tf_prmd == (LA_PRMD_PPLV | LA_PRMD_PIE);
    ok &= tf->tf_estat == 0 && tf->tf_badv == 0;
    ok &= sf->sf_ra == (register_t)proc_trampoline;
    ok &= sf->sf_s[0] == (register_t)fork_callback;
    ok &= sf->sf_s[1] == (register_t)&child && sf->sf_fp == 0;
    ok &= child.p_addr->u_pcb.pcb_onfault == NULL;
    ok &= parent_user.u_pcb.pcb_onfault == (void *)0x1234;
    ok &= parent_user.u_pcb.pcb_tf == &parent_tf;
    ok &= parent_tf.tf_prmd == ~0UL && parent_tf.tf_sp == 0x1003;
    ok &= curcpu()->ci_fpuproc == NULL;
    ok &= memcmp(&child.p_addr->u_pcb.pcb_fpstate, &live, sizeof(live)) == 0;
    cpu_fork(&parent, &child, NULL, NULL, fork_callback, &parent);
    ok &= tf->tf_sp == parent_tf.tf_sp && tf->tf_tp == parent_tf.tf_tp;
    /* Exit must invalidate a live owner, including after a fork. */
    fpu_load(&child);
    cpu_exit(&child);
    ok &= curcpu()->ci_fpuproc == NULL && csr_read(LA_CSR_EUEN) == 0;
    curcpu()->ci_curproc = saved_proc;
    return ok;
}
