/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <uvm/uvm_extern.h>
#include <machine/pmap_lock.h>

#ifdef MULTIPROCESSOR
#error "Instruction synchronization needs kernel CPU registration before SMP"
#endif

void
pmap_proc_iflush(struct process *pr, vaddr_t va, vsize_t len)
{
	/* The acknowledged invalidation path ends with IBAR 0 on each online
	 * CPU. Use its stable registry under the pmap lock so return guarantees
	 * instruction synchronization even for inactive address spaces/aliases.
	 * The bootstrap/UP path still synchronizes locally without registration.
	 */
	unsigned long state = loongarch_pmap_lock();
	(void)pr;
	(void)va;
	(void)len;
	loongarch_pmap_invalidate();
	loongarch_pmap_unlock(state);
}
