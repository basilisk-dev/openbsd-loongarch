/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/exec.h>
#include <sys/proc.h>
#include <sys/user.h>

void
setregs(struct proc *p, struct exec_package *pack, u_long stack,
    struct ps_strings *arginfo)
{
	struct pcb *pcb = &p->p_addr->u_pcb;
	struct trapframe *tf = pcb->pcb_tf;

	/* Initial startup ABI: argc/argv/envp are on the stack; TLS is unset. */
	(void)arginfo;
	fpu_save(p);
	memset(&pcb->pcb_fpstate, 0, sizeof(pcb->pcb_fpstate));
	pcb->pcb_flags &= ~PCB_FPU;
	pcb->pcb_onfault = NULL;
	memset(tf, 0, sizeof(*tf));
	tf->tf_sp = STACKALIGN(stack);
	tf->tf_ra = pack->ep_entry;
	tf->tf_era = pack->ep_entry;
	tf->tf_prmd = LA_PRMD_PPLV | LA_PRMD_PIE;
}
