/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <uvm/uvm_extern.h>

#ifdef MULTIPROCESSOR
#error "Instruction synchronization needs remote CPU coordination for SMP"
#endif

void
pmap_proc_iflush(struct process *pr, vaddr_t va, vsize_t len)
{
	/* LoongArch Vol. 1, section 2.2.8.2: IBAR 0 orders prior stores
	 * against subsequent instruction fetch on this CPU. The operation
	 * covers the entire core, including aliases and inactive address spaces.
	 * No address dereference or current-pmap switch is needed on UP.
	 * Pmap insertion, fault repair and activation already end with IBAR 0
	 * as part of their TLB synchronization.
	 */
	(void)pr;
	(void)va;
	(void)len;
	__asm__ volatile("dbar 0; ibar 0" ::: "memory");
}
