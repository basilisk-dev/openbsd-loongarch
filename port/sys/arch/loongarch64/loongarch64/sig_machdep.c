/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/mount.h>
#include <sys/proc.h>
#include <sys/signalvar.h>
#include <sys/syscallargs.h>
#include <sys/systm.h>
#include <sys/user.h>
#include <uvm/uvm_extern.h>

int
sendsig(sig_t catcher, int sig, sigset_t mask, const siginfo_t *ksip,
    int info, int onstack)
{
	struct proc *p = curproc;
	struct trapframe *tf = p->p_addr->u_pcb.pcb_tf;
	struct sigframe frame, *fp;
	vaddr_t top = tf->tf_sp;

	if (!(p->p_sigstk.ss_flags & SS_DISABLE) &&
	    !sigonstack(tf->tf_sp) && onstack) {
		top = (vaddr_t)p->p_sigstk.ss_sp;
		if (top > VM_MAXUSER_ADDRESS ||
		    p->p_sigstk.ss_size > VM_MAXUSER_ADDRESS - top)
			return 1;
		top = trunc_page(top + p->p_sigstk.ss_size);
	}
	if (top > VM_MAXUSER_ADDRESS || top < sizeof(frame) + VM_MIN_ADDRESS)
		return 1;
	fp = (struct sigframe *)STACKALIGN(top - sizeof(frame));
	memset(&frame, 0, sizeof(frame));
	loongarch_save_sigcontext(p, &frame.sf_sc);
	frame.sf_sc.sc_mask = mask;
	frame.sf_sc.sc_cookie = (long)&fp->sf_sc ^ p->p_p->ps_sigcookie;
	if (info)
		frame.sf_si = *ksip;
	if (copyout(&frame, fp, sizeof(frame)))
		return 1;
	/* The handler returns through the per-process sigreturn trampoline. */
	tf->tf_a0 = sig;
	tf->tf_a1 = info ? (register_t)&fp->sf_si : 0;
	tf->tf_r[6] = (register_t)&fp->sf_sc;
	tf->tf_ra = p->p_p->ps_sigcode;
	tf->tf_sp = (register_t)fp;
	tf->tf_era = (register_t)catcher;
	return 0;
}

int
sys_sigreturn(struct proc *p, void *v, register_t *retval)
{
	struct sys_sigreturn_args *uap = v;
	struct sigcontext sc, *user_sc = SCARG(uap, sigcntxp);
	int error;

	if (PROC_PC(p) != p->p_p->ps_sigcoderet) {
		sigexit(p, SIGILL);
		return EPERM;
	}
	if (copyin(user_sc, &sc, sizeof(sc)))
		return EFAULT;
	if (sc.sc_cookie != ((long)user_sc ^ p->p_p->ps_sigcookie)) {
		sigexit(p, SIGILL);
		return EFAULT;
	}
	/* Invalidate the user cookie using the same policy as the other ports. */
	sc.sc_cookie = 0;
	(void)copyout(&sc.sc_cookie, (char *)user_sc +
	    offsetof(struct sigcontext, sc_cookie), sizeof(sc.sc_cookie));
	error = loongarch_restore_sigcontext(p, &sc);
	if (error)
		return error;
	p->p_sigmask = sc.sc_mask & ~sigcantmask;
	return EJUSTRETURN;
}
