/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <sys/user.h>
#include <uvm/uvm_extern.h>

void loongarch_switch_stack(struct pcb *, struct pcb *);

void
cpu_switchto(struct proc *old, struct proc *new)
{
	struct cpu_info *ci = curcpu();
	struct pcb *newpcb = &new->p_addr->u_pcb;
	struct pcb *oldpcb = old ? &old->p_addr->u_pcb : NULL;
	unsigned long state = intr_disable();

	/* Eagerly save the outgoing owner; the new process starts with FP off. */
	if (ci->ci_fpuproc != NULL)
		fpu_save(ci->ci_fpuproc);
	csr_write(LA_CSR_EUEN, 0);
	new->p_cpu = ci;
	new->p_stat = SONPROC;
	ci->ci_curproc = new;
	ci->ci_curpcb = newpcb;
	pmap_switch(vm_map_pmap(&new->p_vmspace->vm_map));
	/* Kernel mode always uses the current stack. tp/KSAVE1 identify this CPU. */
	csr_write(LA_CSR_KSAVE0, 0);
	loongarch_switch_stack(oldpcb, newpcb);
	/* Resuming this continuation means another switch selected us again. */
	intr_restore(state);
}
