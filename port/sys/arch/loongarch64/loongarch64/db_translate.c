/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <machine/db_memory.h>
#include <machine/pte.h>
#include <machine/vmparam.h>

int
db_la_translate(uint64_t root, uint64_t va, int kernel,
    int (*read_entry)(void *, uint64_t, uint64_t *), void *arg, uint64_t *pa)
{
	uint64_t entry, table = root;
	int level;

	if (kernel && va >= DMAP_MIN_ADDRESS && va < DMAP_MAX_ADDRESS) {
		*pa = va - DMAP_MIN_ADDRESS;
		return 1;
	}
	if (kernel) {
		if (va < VM_MIN_KERNEL_ADDRESS || va >= VM_MAX_KERNEL_ADDRESS)
			return 0;
	} else if (va >= VM_MAXUSER_ADDRESS)
		return 0;
	for (level = 3; level >= 0; level--) {
		/* Directory words contain only an aligned physical pointer.
		 * Reject malformed pointers before the reader can touch them.
		 */
		if (table == 0 || (table & ~LA_PTE_PA_MASK) != 0 ||
		    !read_entry(arg, table + LA_PT_INDEX(va, level) * 8, &entry))
			return 0;
		if (level != 0) {
			table = entry;
			continue;
		}
		/* Resident reference-tracking entries can have hardware V clear.
		 * The port's software PRESENT bit is the authoritative test.
		 */
		if ((entry & LA_PTE_PRESENT) == 0)
			return 0;
		*pa = (entry & LA_PTE_PA_MASK) | (va & 0xfff);
	}
	return 1;
}
