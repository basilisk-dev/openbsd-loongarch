/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <sys/ptrace.h>
#include <sys/user.h>
#include <machine/fpu.h>

CTASSERT(sizeof(struct fpreg) == FP_SIZE);
CTASSERT(offsetof(struct fpreg, fp_fcc) == FP_FCC);
CTASSERT(offsetof(struct fpreg, fp_fcsr) == FP_FCSR);
CTASSERT(offsetof(struct fpreg, fp_pad) == FP_PAD);
CTASSERT(offsetof(struct fpreg, fp_upper) == FP_UPPER);

static unsigned long
fpu_enables(void)
{
	unsigned int features = cpucfg(2);
	unsigned long enables = LA_EUEN_FPE;
	if (features & LA_CPUCFG2_LSX) {
		enables |= LA_EUEN_SXE;
		if (features & LA_CPUCFG2_LASX)
			enables |= LA_EUEN_ASXE;
	}
	return enables;
}

/* cpu_switchto() eagerly saves and clears the outgoing owner before a
 * process can migrate. Stopped processes therefore have no remote FP owner;
 * ptrace/fork/exit operate on the saved PCB or the current CPU owner.
 * Scheduler/exit/ptrace must relinquish ownership before reusing a process.
 * Save all supported vector lanes together with scalar FP state. LBT stays off.
 */
void
fpu_save(struct proc *p)
{
	unsigned long state = intr_disable();

	if (curcpu()->ci_fpuproc == p) {
		csr_write(LA_CSR_EUEN, fpu_enables());
		loongarch_fp_save(&p->p_addr->u_pcb.pcb_fpstate);
		csr_write(LA_CSR_EUEN, 0);
		curcpu()->ci_fpuproc = NULL;
	}
	intr_restore(state);
}

void
fpu_load(struct proc *p)
{
	struct pcb *pcb = &p->p_addr->u_pcb;
	unsigned long state = intr_disable();

	if (curcpu()->ci_fpuproc != p) {
		if (curcpu()->ci_fpuproc != NULL)
			fpu_save(curcpu()->ci_fpuproc);
		if (!(pcb->pcb_flags & PCB_FPU)) {
			memset(&pcb->pcb_fpstate, 0, sizeof(pcb->pcb_fpstate));
			pcb->pcb_flags |= PCB_FPU;
		}
		csr_write(LA_CSR_EUEN, fpu_enables());
		loongarch_fp_load(&pcb->pcb_fpstate);
		curcpu()->ci_fpuproc = p;
	}
	csr_write(LA_CSR_EUEN, fpu_enables());
	intr_restore(state);
}

int
process_read_fpregs(struct proc *p, struct fpreg *regs)
{
	fpu_save(p);
	if (p->p_addr->u_pcb.pcb_flags & PCB_FPU)
		*regs = p->p_addr->u_pcb.pcb_fpstate;
	else
		memset(regs, 0, sizeof(*regs));
	regs->fp_pad = 0;
	return 0;
}

#ifdef PTRACE
int
process_write_fpregs(struct proc *p, struct fpreg *regs)
{
	if ((regs->fp_fcsr & ~FCSR_MASK) || (regs->fp_fcc & ~FCC_MASK))
		return EINVAL;
	fpu_save(p);
	p->p_addr->u_pcb.pcb_fpstate = *regs;
	p->p_addr->u_pcb.pcb_fpstate.fp_pad = 0;
	p->p_addr->u_pcb.pcb_flags |= PCB_FPU;
	return 0;
}
#endif
