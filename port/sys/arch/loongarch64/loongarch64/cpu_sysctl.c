/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/sysctl.h>

int
cpu_sysctl(int *name, u_int namelen, void *oldp, size_t *oldlenp,
    void *newp, size_t newlen, struct proc *p)
{
	if (namelen != 1)
		return ENOTDIR;
	if (name[0] < CPU_CPUCFG0 || name[0] > CPU_CPUCFG6)
		return EOPNOTSUPP;
	/* Preserve the full 32-bit configuration word. MI performs copyout,
	 * size negotiation, and rejection of writes to these read-only nodes. */
	return sysctl_rdint(oldp, oldlenp, newp, cpucfg(name[0] - CPU_CPUCFG0));
}
