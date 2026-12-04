/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <sys/user.h>
#include <sys/signalvar.h>
#include <sys/siginfo.h>
#include <sys/syscall_mi.h>
#include <machine/syscall.h>
#ifdef DDB
#include <machine/db_machdep.h>
#endif

void loongarch_cpu_intr(struct trapframe *);

static void
trap_signal(struct proc *p, int sig, int code, vaddr_t addr)
{
	union sigval sv;

	sv.sival_ptr = (void *)addr;
	trapsignal(p, sig, 0, code, sv);
}

/* Returns zero for exceptions that cannot be resolved by a VM fault. */
static vm_prot_t
fault_access(unsigned int code)
{
	switch (code) {
	case LA_ECODE_PIL:
	case LA_ECODE_PNR:
		return PROT_READ;
	case LA_ECODE_PIS:
	case LA_ECODE_PME:
		return PROT_WRITE;
	case LA_ECODE_PIF:
	case LA_ECODE_PNX:
		return PROT_EXEC;
	default:
		return 0;
	}
}

static int
resolve_fault(struct proc *p, struct trapframe *tf, vm_prot_t access, int user)
{
	struct vm_map *map;
	struct pcb *pcb = curcpu()->ci_curpcb;
	vaddr_t va = trunc_page(tf->tf_badv);
	caddr_t onfault = NULL;
	int error;

	if (user || tf->tf_badv < VM_MAXUSER_ADDRESS) {
		if (p == NULL || tf->tf_badv >= VM_MAXUSER_ADDRESS)
			return EFAULT;
		map = &p->p_vmspace->vm_map;
	} else {
		if (tf->tf_badv < VM_MIN_KERNEL_ADDRESS ||
		    tf->tf_badv >= VM_MAX_KERNEL_ADDRESS)
			return EFAULT;
		map = kernel_map;
	}
	if (map == NULL || (!user && curcpu()->ci_idepth != 0))
		return EFAULT;
	if (user && !uvm_map_inentry(p, &p->p_spinentry, PROC_STACK(p),
	    "[%s]%d/%d sp=%lx inside %lx-%lx: not MAP_STACK\n",
	    uvm_map_inentry_sp, map->sserial))
		return 0; /* The MI check has already arranged signal/exit handling. */
	if (pmap_fault_fixup(map->pmap, va, access))
		return 0;
	/* A fault inside UVM must not return through an outer copy recovery PC. */
	if (pcb != NULL) {
		onfault = pcb->pcb_onfault;
		pcb->pcb_onfault = NULL;
	}
	error = uvm_fault(map, va, 0, access);
	if (pcb != NULL)
		pcb->pcb_onfault = onfault;
	if (error == 0 && map != kernel_map)
		uvm_grow(p, va);
	return error;
}

static void
user_fault_signal(struct proc *p, struct trapframe *tf, int error)
{
	int sig = SIGSEGV, code = SEGV_MAPERR;

	if (error == ENOMEM) {
		sig = SIGKILL;
		code = 0;
	} else if (error == EIO) {
		sig = SIGBUS;
		code = BUS_OBJERR;
	} else if (error == EACCES)
		code = SEGV_ACCERR;
	trap_signal(p, sig, code, tf->tf_badv);
}

void
loongarch_trap(struct trapframe *tf)
{
	struct cpu_info *ci = curcpu();
	struct proc *p = ci->ci_curproc;
	unsigned int code = (tf->tf_estat >> LA_ESTAT_ECODE_SHIFT) &
	    LA_ESTAT_ECODE_MASK;
	int user = (tf->tf_prmd & LA_PRMD_PPLV) == 3;
	vm_prot_t access;
	int error;

	KASSERT((csr_read(LA_CSR_CRMD) & LA_CRMD_IE) == 0);
#ifdef DDB
	if (!user && code != 0 &&
	    (code == LA_ECODE_BRK || (db_active && db_cpus_stopped()))) {
		if (kdb_trap(code, tf))
			return;
		panic("unrecoverable debugger exception %u", code);
	}
#endif
	if (user) {
		KASSERT(p != NULL);
		p->p_addr->u_pcb.pcb_tf = tf;
	}
	if (code == 0) {
		atomic_inc_int(&uvmexp.intrs);
		ci->ci_idepth++;
		loongarch_cpu_intr(tf);
		ci->ci_idepth--;
		goto out;
	}
	atomic_inc_int(&uvmexp.traps);
	if (user || (tf->tf_prmd & LA_PRMD_PIE))
		intr_enable();
	if (user)
		refreshcreds(p);
	access = fault_access(code);
	if (access != 0) {
		error = resolve_fault(p, tf, access, user);
		if (error == 0)
			goto out;
		if (user) {
			user_fault_signal(p, tf, error);
			goto out;
		}
	}
	if (!user) {
		if (ci->ci_idepth == 0 && loongarch_copyfault(tf))
			return;
		panic("kernel exception %u at %lx address %lx", code,
		    tf->tf_era, tf->tf_badv);
	}
	switch (code) {
	case LA_ECODE_SYS:
		loongarch_syscall(tf);
		break;
	case LA_ECODE_FPD:
	case LA_ECODE_SXD:
	case LA_ECODE_ASXD:
		fpu_load(p);
		break; /* retry with supported FP/vector state enabled */
	case LA_ECODE_FPE: {
		unsigned int cause;
		int si_code = FPE_FLTINV;
		fpu_save(p);
		cause = p->p_addr->u_pcb.pcb_fpstate.fp_fcsr;
		cause = (cause >> 24) & cause & 0x1f;
		if (cause & 0x10) si_code = FPE_FLTINV;
		else if (cause & 0x08) si_code = FPE_FLTDIV;
		else if (cause & 0x04) si_code = FPE_FLTOVF;
		else if (cause & 0x02) si_code = FPE_FLTUND;
		else if (cause & 0x01) si_code = FPE_FLTRES;
		trap_signal(p, SIGFPE, si_code, tf->tf_era);
		break;
	}
	case LA_ECODE_BRK:
		trap_signal(p, SIGTRAP, TRAP_BRKPT, tf->tf_era);
		break;
	case LA_ECODE_ALE:
		trap_signal(p, SIGBUS, BUS_ADRALN, tf->tf_badv);
		break;
	case LA_ECODE_ADE:
		trap_signal(p, SIGSEGV, SEGV_MAPERR, tf->tf_badv);
		break;
	case LA_ECODE_PPI:
		trap_signal(p, SIGSEGV, SEGV_ACCERR, tf->tf_badv);
		break;
	default:
		/* Includes illegal/privileged instructions and disabled vectors. */
		trap_signal(p, SIGILL, ILL_ILLOPC, tf->tf_era);
		break;
	}
out:
	return;
}

/* Every return to PLV3, including the fork trampoline, comes through here.
 * The assembly return path holds a complete frame and restores caller-saved
 * registers after this call. It must not enable interrupts after we return.
 */
void
loongarch_user_return(struct trapframe *tf)
{
	struct cpu_info *ci = curcpu();
	struct proc *p = ci->ci_curproc;

	KASSERT(p != NULL);
	KASSERT((tf->tf_prmd & LA_PRMD_PPLV) == 3);
	p->p_addr->u_pcb.pcb_tf = tf;
	intr_enable();
	userret(p);
	/* Close the AST check/return race by leaving interrupts disabled. */
	intr_disable();
	while (p->p_md.md_astpending) {
		p->p_md.md_astpending = 0;
		intr_enable();
		mi_ast(p, curcpu()->ci_want_resched);
		userret(p);
		intr_disable();
	}
}

void
need_resched(struct cpu_info *ci)
{
	ci->ci_want_resched = 1;
	if (ci->ci_curproc != NULL) {
		aston(ci->ci_curproc);
		cpu_kick(ci);
	}
}
