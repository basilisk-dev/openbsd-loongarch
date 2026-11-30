/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <sys/user.h>
#include <machine/vmparam.h>
#include <machine/fpu.h>

void
loongarch_save_sigcontext(struct proc *p, struct sigcontext *sc)
{
	struct pcb *pcb = &p->p_addr->u_pcb;
	struct trapframe *tf = pcb->pcb_tf;

	fpu_save(p);
	memset(sc, 0, sizeof(*sc));
	for (int i = 1; i < 32; i++)
		sc->sc_regs[i] = tf->tf_r[i];
	sc->sc_pc = tf->tf_era;
	if (pcb->pcb_flags & PCB_FPU) {
		memcpy(sc->sc_f, pcb->pcb_fpstate.fp_f, sizeof(sc->sc_f));
		memcpy(sc->sc_upper, pcb->pcb_fpstate.fp_upper, sizeof(sc->sc_upper));
		sc->sc_fcc = pcb->pcb_fpstate.fp_fcc;
		sc->sc_fcsr = pcb->pcb_fpstate.fp_fcsr;
		sc->sc_flags = SC_FPU;
	}
}

int
loongarch_restore_sigcontext(struct proc *p, const struct sigcontext *sc)
{
	struct pcb *pcb = &p->p_addr->u_pcb;
	struct trapframe *tf = pcb->pcb_tf;

	/* Validate everything before touching either live or saved state. */
	if ((vaddr_t)sc->sc_pc < VM_MIN_ADDRESS ||
	    (vaddr_t)sc->sc_pc >= VM_MAXUSER_ADDRESS || (sc->sc_pc & 3) ||
	    (vaddr_t)sc->sc_regs[3] >= VM_MAXUSER_ADDRESS ||
	    (sc->sc_flags & ~SC_FPU) ||
	    ((sc->sc_flags & SC_FPU) &&
	    ((sc->sc_fcc & ~FCC_MASK) || (sc->sc_fcsr & ~FCSR_MASK))))
		return EINVAL;
	fpu_save(p);
	memset(&pcb->pcb_fpstate, 0, sizeof(pcb->pcb_fpstate));
	pcb->pcb_flags &= ~PCB_FPU;
	if (sc->sc_flags & SC_FPU) {
		memcpy(pcb->pcb_fpstate.fp_f, sc->sc_f, sizeof(sc->sc_f));
		memcpy(pcb->pcb_fpstate.fp_upper, sc->sc_upper, sizeof(sc->sc_upper));
		pcb->pcb_fpstate.fp_fcc = sc->sc_fcc;
		pcb->pcb_fpstate.fp_fcsr = sc->sc_fcsr;
		pcb->pcb_flags |= PCB_FPU;
	}
	tf->tf_r[0] = 0;
	for (int i = 1; i < 32; i++)
		tf->tf_r[i] = sc->sc_regs[i];
	tf->tf_era = sc->sc_pc;
	/* User data cannot select privilege, interrupt state or extension enables. */
	tf->tf_prmd = LA_PRMD_PPLV | LA_PRMD_PIE;
	tf->tf_estat = tf->tf_badv = 0;
	return 0;
}
