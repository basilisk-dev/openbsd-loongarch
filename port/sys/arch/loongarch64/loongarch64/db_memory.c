/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <machine/db_machdep.h>
#include <machine/db_memory.h>
#include <machine/kcore.h>
#include <ddb/db_access.h>
#include <ddb/db_command.h>

static int
db_read_entry(void *arg, uint64_t pa, uint64_t *entry)
{
	(void)arg;
	if ((pa & 7) != 0 || !loongarch_pa_is_ram(pa, sizeof(*entry)))
		return 0;
	*entry = *(volatile uint64_t *)PHYS_TO_DMAP(pa);
	return 1;
}

static int
db_resolve(vaddr_t va, size_t size, uint64_t *pa)
{
	pmap_t pm = pmap_kernel();
	int kernel = va >= VM_MAXUSER_ADDRESS;

	if (!kernel) {
		if (curproc == NULL || curproc->p_vmspace == NULL)
			return 0;
		pm = curproc->p_vmspace->vm_map.pmap;
		if (pm == NULL)
			return 0;
	}
	if (!db_la_translate(pm->pm_rootpa, va, kernel, db_read_entry, NULL, pa))
		return 0;
	return loongarch_pa_is_ram(*pa, size);
}

static int
db_validate_range(vaddr_t va, size_t size)
{
	uint64_t pa;
	size_t count;

	if (!db_cpus_stopped() || size > UINT64_MAX - va)
		return 0;
	while (size != 0) {
		count = MIN(size, PAGE_SIZE - (va & PAGE_MASK));
		if (!db_resolve(va, count, &pa))
			return 0;
		va += count;
		size -= count;
	}
	return 1;
}

void
db_read_bytes(vaddr_t va, size_t size, void *data)
{
	uint64_t pa;
	size_t count;
	char *out = data;

	if (size == 0)
		return;
	if (!db_validate_range(va, size)) {
		memset(data, 0, size);
		db_error("DDB: unreadable RAM range or CPUs not stopped\n");
		return;
	}
	while (size != 0) {
		count = MIN(size, PAGE_SIZE - (va & PAGE_MASK));
		if (!db_resolve(va, count, &pa)) {
			memset(out, 0, size);
			db_error("DDB: mapping changed during read\n");
			return;
		}
		memcpy(out, (const void *)PHYS_TO_DMAP(pa), count);
		out += count;
		va += count;
		size -= count;
	}
}

void
db_write_bytes(vaddr_t va, size_t size, void *data)
{
	uint64_t pa;
	size_t count;
	const char *in = data;

	if (size == 0)
		return;
	/* Validate every page before changing any byte. With CPUs quiesced the
	 * mappings stay stable, including read-only text patched via cached RAM.
	 */
	if (!db_validate_range(va, size)) {
		db_error("DDB: unwritable RAM range or CPUs not stopped\n");
		return;
	}
	while (size != 0) {
		count = MIN(size, PAGE_SIZE - (va & PAGE_MASK));
		if (!db_resolve(va, count, &pa)) {
			db_sync_instruction();
			db_error("DDB: mapping changed during write\n");
			return;
		}
		memcpy((void *)PHYS_TO_DMAP(pa), in, count);
		in += count;
		va += count;
		size -= count;
	}
	db_sync_instruction();
}
