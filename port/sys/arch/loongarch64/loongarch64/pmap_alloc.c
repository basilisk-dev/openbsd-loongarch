/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>
#include <uvm/uvm.h>

#ifdef MULTIPROCESSOR
#error "Kernel pmap growth needs SMP serialization"
#endif

static int
pmap_alloc_kernel_table(void *arg, paddr_t *pa)
{
	struct vm_page *pg;

	(void)arg;
	if (!uvm.page_init_done)
		return uvm_page_physget(pa);
	pg = uvm_pagealloc(NULL, 0, NULL, UVM_PGA_USERESERVE);
	if (pg == NULL)
		return 0;
	*pa = VM_PAGE_TO_PHYS(pg);
	return 1;
}

vaddr_t
pmap_growkernel(vaddr_t end)
{
	unsigned long state;
	vaddr_t covered;
	int s;

	s = splvm();
	state = loongarch_pmap_lock();
	covered = pmap_growkernel_alloc(end, pmap_alloc_kernel_table, NULL);
	loongarch_pmap_unlock(state);
	splx(s);
	return covered;
}
