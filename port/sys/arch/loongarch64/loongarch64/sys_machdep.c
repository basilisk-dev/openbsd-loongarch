/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/mount.h>
#include <sys/proc.h>
#include <sys/pledge.h>
#include <sys/syscallargs.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>
#include <machine/sysarch.h>

int
sys_sysarch(struct proc *p, void *v, register_t *retval)
{
	struct sys_sysarch_args *uap = v;
	struct loongarch_sync_icache_args args = {0};
	int op = SCARG(uap, op), error;

	if ((p->p_p->ps_flags & PS_PLEDGE) && op != LOONGARCH_SYNC_ICACHE)
		return pledge_fail(p, EINVAL, 0);
	if (op != LOONGARCH_SYNC_ICACHE)
		return EINVAL;
	/* NULL requests whole-process synchronization. Non-NULL ranges must
	 * remain in user space; check subtraction to avoid wraparound.
	 */
	if (SCARG(uap, parms) != NULL) {
		error = copyin(SCARG(uap, parms), &args, sizeof(args));
		if (error)
			return error;
		if (args.addr > VM_MAXUSER_ADDRESS ||
		    args.len > VM_MAXUSER_ADDRESS - args.addr)
			return EINVAL;
	}
	pmap_proc_iflush(p->p_p, args.addr, args.len);
	return 0;
}
