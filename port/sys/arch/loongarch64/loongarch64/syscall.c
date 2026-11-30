/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <sys/user.h>
#include <sys/syscall.h>
#include <sys/syscall_mi.h>
#include <machine/syscall.h>

/* Called for a PLV3 syscall with ERA still pointing at the instruction.
 * The trap dispatcher must establish the current process and refresh creds.
 */
void
loongarch_syscall(struct trapframe *tf)
{
	struct proc *p = curcpu()->ci_curproc;
	register_t code = tf->tf_r[LA_SYSCALL_REG];
	register_t rval[2] = {0, 0};
	const struct sysent *callp;
	int error = ENOSYS;

	KASSERT((tf->tf_prmd & LA_PRMD_PPLV) == 3);
	p->p_addr->u_pcb.pcb_tf = tf;
	tf->tf_era += LA_SYSCALL_INSN_SIZE;
	atomic_inc_int(&uvmexp.syscalls);
	/* Validate the full register width before indexing the table. */
	if (code > 0 && code < SYS_MAXSYSCALL) {
		callp = &sysent[code];
		KASSERT(callp->sy_argsize <= LA_SYSCALL_NARGS * sizeof(register_t));
		error = mi_syscall(p, code, callp, &tf->tf_a0, rval);
	}
	loongarch_syscall_result(tf, error, rval);
	mi_syscall_return(p, code, error, rval);
}

void
child_return(void *arg)
{
	struct proc *p = arg;
	register_t rval[2] = {0, 1};

	loongarch_syscall_result(p->p_addr->u_pcb.pcb_tf, 0, rval);
	KERNEL_UNLOCK();
	mi_child_return(p);
}
