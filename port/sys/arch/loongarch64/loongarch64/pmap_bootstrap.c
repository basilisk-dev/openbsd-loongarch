/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>
#include <machine/pte.h>
#include <machine/tlb.h>

#ifdef MULTIPROCESSOR
#error "Bootstrap is implemented for a single CPU only"
#endif

#define BOOTSTRAP_KVA_RESERVE (16UL << 20)
static vaddr_t virtual_avail;
struct bootstrap_arena {
	paddr_t next, end;
};

static int
bootstrap_alloc(void *arg, paddr_t *pa)
{
	struct bootstrap_arena *arena = arg;

	if (arena->next == arena->end)
		return 0;
	*pa = arena->next;
	arena->next += PAGE_SIZE;
	memset((void *)PHYS_TO_DMAP(*pa), 0, PAGE_SIZE);
	return 1;
}

/* Called before UVM with interrupts disabled, cached DMAP configured, and
 * the refill handler installed. Code/stack must remain accessible through the
 * old root or a direct window until this root is installed. When using the old
 * root, the caller must execute within the image mapped at the same VA here.
 * The caller supplies bounds from the loaded image and a verified RAM extent;
 * this routine neither discovers RAM nor assumes that physical holes are RAM.
 */
paddr_t
pmap_bootstrap(const struct pmap_bootstrap_info *bi)
{
	struct bootstrap_arena arena = {bi->table_start, bi->table_end};
	pmap_t pm = pmap_kernel();
	paddr_t root, pa;
	vaddr_t va, target;
	vm_prot_t prot;

	if ((bi->kernel_start | bi->text_end | bi->rodata_end |
	    bi->kernel_end | bi->table_start | bi->table_end) & PAGE_MASK)
		panic("pmap_bootstrap: unaligned bounds");
	if (bi->kernel_start == 0 || bi->kernel_start >= bi->text_end ||
	    bi->text_end > bi->rodata_end || bi->rodata_end > bi->kernel_end ||
	    bi->kernel_end > bi->table_start ||
	    bi->table_start >= bi->table_end ||
	    bi->table_end > DMAP_MAX_ADDRESS - DMAP_MIN_ADDRESS ||
	    bi->kernel_end - bi->kernel_start >
	    VM_MAX_KERNEL_ADDRESS - KERNBASE - BOOTSTRAP_KVA_RESERVE)
		panic("pmap_bootstrap: invalid physical bounds");
	if (pm->pm_root != NULL || pm->pm_stats.resident_count != 0 ||
	    pm->pm_stats.wired_count != 0 ||
	    (csr_read(LA_CSR_CRMD) & LA_CRMD_IE))
		panic("pmap_bootstrap: invalid initial state");
	if (!bootstrap_alloc(&arena, &root))
		panic("pmap_bootstrap: no root page");
	pm->pm_root = (pt_entry_t *)PHYS_TO_DMAP(root);
	pm->pm_rootpa = root;
	pmap_maxkvaddr = VM_MIN_KERNEL_ADDRESS;
	virtual_avail = KERNBASE + bi->kernel_end - bi->kernel_start;
	target = virtual_avail + BOOTSTRAP_KVA_RESERVE;
	if (pmap_growkernel_alloc(target, bootstrap_alloc, &arena) < target)
		panic("pmap_bootstrap: table arena exhausted");
	for (pa = bi->kernel_start, va = KERNBASE; pa < bi->kernel_end;
	    pa += PAGE_SIZE, va += PAGE_SIZE) {
		prot = PROT_READ;
		if (pa < bi->text_end)
			prot |= PROT_EXEC;
		else if (pa >= bi->rodata_end)
			prot |= PROT_WRITE;
		pmap_kenter_pa(va, pa, prot);
	}
	__asm__ volatile("dbar 0" ::: "memory");
	csr_write(LA_CSR_PGDH, root);
	loongarch_tlb_flush_all();
	return arena.next;
}

void
pmap_virtual_space(vaddr_t *start, vaddr_t *end)
{
	if (virtual_avail == 0)
		panic("pmap_virtual_space: bootstrap not complete");
	*start = virtual_avail;
	*end = VM_MAX_KERNEL_ADDRESS;
}
