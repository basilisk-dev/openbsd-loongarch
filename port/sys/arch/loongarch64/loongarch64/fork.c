/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <sys/user.h>
#include <uvm/uvm_extern.h>

void
cpu_fork(struct proc *parent, struct proc *child, void *stack, void *tcb,
    void (*func)(void *), void *arg)
{
	struct pcb *pcb = &child->p_addr->u_pcb;
	struct pcb *ppcb = &parent->p_addr->u_pcb;
	struct trapframe *tf;
	struct switchframe *sf;

	CTASSERT((TF_SIZE & STACKALIGNBYTES) == 0);
	CTASSERT((SF_SIZE & STACKALIGNBYTES) == 0);
	CTASSERT(sizeof(struct user) + TF_SIZE + SF_SIZE < USPACE);
	/* A live hardware context must be materialized before copying the PCB. */
	fpu_save(parent);
	*pcb = *ppcb;
	pcb->pcb_onfault = NULL;
	child->p_md.md_astpending = 0;
	pmap_activate(child);

	tf = (struct trapframe *)STACKALIGN((vaddr_t)child->p_addr + USPACE - TF_SIZE);
	*tf = *ppcb->pcb_tf;
	pcb->pcb_tf = tf;
	if (stack != NULL)
		tf->tf_sp = STACKALIGN(stack);
	if (tcb != NULL)
		tf->tf_tp = (register_t)tcb;
	tf->tf_r[0] = 0;
	tf->tf_a0 = 0;
	tf->tf_a1 = 0;
	tf->tf_prmd = LA_PRMD_PPLV | LA_PRMD_PIE;
	tf->tf_estat = 0;
	tf->tf_badv = 0;

	sf = (struct switchframe *)tf - 1;
	memset(sf, 0, sizeof(*sf));
	sf->sf_ra = (register_t)proc_trampoline;
	sf->sf_s[0] = (register_t)func;
	sf->sf_s[1] = (register_t)arg;
	pcb->pcb_sp = (register_t)sf;
}

void
cpu_exit(struct proc *p)
{
	/* No CPU may retain a pointer to a PCB that is about to be freed. */
	fpu_save(p);
}
