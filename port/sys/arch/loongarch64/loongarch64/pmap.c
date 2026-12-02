/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>

struct pmap kernel_pmap_ = {
	.pm_mtx = MUTEX_INITIALIZER(IPL_VM),
	.pm_refs = 1,
};

int
pmap_extract(pmap_t pm, vaddr_t va, paddr_t *pap)
{
	int found;
	unsigned long state;

	state = loongarch_pmap_lock();
	found = pmap_extract_locked(pm, va, pap);
	loongarch_pmap_unlock(state);
	return found;
}
