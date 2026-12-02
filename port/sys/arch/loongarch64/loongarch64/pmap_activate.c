/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <uvm/uvm_extern.h>
#include <machine/pte.h>
#include <machine/tlb.h>

#ifdef MULTIPROCESSOR
#error "Address-space switching requires SMP pmap lifetime tracking"
#endif

/* Initial UP policy: ASID zero, full local invalidation at each switch.
 * PGDH always names the shared kernel root. Only PGDL changes here.
 * The scheduler must call this after selecting the new current process.
 */
void
pmap_switch(pmap_t pm)
{
	unsigned long state;
	paddr_t root = pm == pmap_kernel() ? 0 : pm->pm_rootpa;

	if (pm != pmap_kernel() &&
	    (root == 0 || (root & ~LA_PTE_PA_MASK) != 0))
		panic("pmap_switch: invalid user root");
	state = loongarch_pmap_lock();
	__asm__ volatile("dbar 0" ::: "memory");
	csr_write(LA_CSR_PGDL, root);
	csr_write(LA_CSR_ASID, 0);
	loongarch_tlb_flush_all();
	curcpu()->ci_curpm = pm;
	loongarch_pmap_unlock(state);
}

void
pmap_activate(struct proc *p)
{
	unsigned long state = intr_disable();

	/* Fork also calls this for a child that is not running yet. */
	if (p == curcpu()->ci_curproc)
		pmap_switch(vm_map_pmap(&p->p_vmspace->vm_map));
	intr_restore(state);
}

void
pmap_deactivate(struct proc *p)
{
	unsigned long state = intr_disable();

	if (p == curcpu()->ci_curproc &&
	    curcpu()->ci_curpm == vm_map_pmap(&p->p_vmspace->vm_map))
		pmap_switch(pmap_kernel());
	intr_restore(state);
}
