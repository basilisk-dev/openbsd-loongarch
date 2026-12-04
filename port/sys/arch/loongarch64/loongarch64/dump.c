/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/conf.h>
#include <sys/core.h>
#include <sys/kcore.h>
#include <uvm/uvm_extern.h>
#include <machine/kcore.h>

/* The immutable RAM inventory includes the kernel and loader allocations. */
static cpu_kcore_hdr_t dump_header;
u_long dumpmag = 0x8fca0101;
int dumpsize;
long dumplo;

#define DUMP_HEADER_SIZE roundup(ALIGN(sizeof(kcore_seg_t)) + \
    sizeof(cpu_kcore_hdr_t), DEV_BSIZE)
static char dump_buffer[DUMP_HEADER_SIZE] __aligned(8);

/* The inventory is immutable after early memory discovery. This query needs
 * no VM locks and includes RAM reserved for the kernel and page tables.
 */
int
loongarch_pa_is_ram(paddr_t pa, psize_t size)
{
	const phys_ram_seg_t *r = dump_header.ram_segs;
	unsigned int i;

	if (size == 0)
		return 0;
	for (i = 0; i < dump_header.nram_segs; i++) {
		if (pa >= r[i].start && pa - r[i].start < r[i].size &&
		    size <= r[i].size - (pa - r[i].start))
			return 1;
	}
	return 0;
}

void
loongarch_dumpmem_add(paddr_t start, psize_t size)
{
	phys_ram_seg_t *r = dump_header.ram_segs;
	paddr_t end = start + size;
	unsigned int i, pos;

	for (i = 0; i < dump_header.nram_segs;) {
		paddr_t oldend = r[i].start + r[i].size;
		if (start < oldend && end > r[i].start)
			panic("dump: overlapping RAM ranges");
		if (end == r[i].start || start == oldend) {
			start = MIN(start, r[i].start);
			end = MAX(end, oldend);
			r[i] = r[--dump_header.nram_segs];
			i = 0;
		} else
			i++;
	}
	if (dump_header.nram_segs == NPHYS_RAM_SEGS)
		panic("dump: too many RAM ranges");
	pos = dump_header.nram_segs++;
	/* Insertion sort also repairs the order after merged entries were removed. */
	r[pos].start = start;
	r[pos].size = end - start;
	for (i = 1; i < dump_header.nram_segs; i++) {
		phys_ram_seg_t entry = r[i];
		for (pos = i; pos > 0 && r[pos - 1].start > entry.start; pos--)
			r[pos] = r[pos - 1];
		r[pos] = entry;
	}
}

void
dumpconf(void)
{
	uint64_t pages = 0;
	daddr_t blocks, needed;
	unsigned int i;

	dumpsize = 0;
	dumplo = 0;
	if (dumpdev == NODEV || major(dumpdev) >= nblkdev ||
	    bdevsw[major(dumpdev)].d_psize == NULL ||
	    bdevsw[major(dumpdev)].d_dump == NULL)
		return;
	blocks = (*bdevsw[major(dumpdev)].d_psize)(dumpdev);
	for (i = 0; i < dump_header.nram_segs; i++)
		pages += atop(dump_header.ram_segs[i].size);
	if (pages == 0 || pages > INT_MAX)
		return;
	needed = ctod(pages) + btodb(DUMP_HEADER_SIZE);
	/* Never overwrite the label or dump beyond the selected swap partition. */
	if (blocks <= ctod(1) || needed > blocks - ctod(1))
		return;
	dumplo = blocks - needed;
	dumpsize = pages;
}

void
dumpsys(void)
{
	kcore_seg_t *seg = (void *)dump_buffer;
	int (*dump)(dev_t, daddr_t, caddr_t, size_t);
	daddr_t block;
	uint64_t offset, size;
	unsigned int i;
	int error;

	dumpconf();
	if (dumpsize == 0) {
		printf("crash dump: no suitable dump partition\n");
		return;
	}
	dump_header.version = LOONGARCH_KCORE_VERSION;
	dump_header.page_shift = PAGE_SHIFT;
	dump_header.pgdir_pa = pmap_kernel()->pm_rootpa;
	memset(dump_buffer, 0, sizeof(dump_buffer));
	CORE_SETMAGIC(*seg, KCORE_MAGIC, MID_MACHINE, CORE_CPU);
	seg->c_size = sizeof(dump_buffer) - ALIGN(sizeof(*seg));
	memcpy(dump_buffer + ALIGN(sizeof(*seg)), &dump_header, sizeof(dump_header));
	dump = bdevsw[major(dumpdev)].d_dump;
	printf("dumping %d pages to dev %u,%u offset %ld\n", dumpsize,
	    major(dumpdev), minor(dumpdev), dumplo);
	error = (*dump)(dumpdev, dumplo, dump_buffer, sizeof(dump_buffer));
	block = dumplo + btodb(sizeof(dump_buffer));
	for (i = 0; !error && i < dump_header.nram_segs; i++) {
		for (offset = 0; offset < dump_header.ram_segs[i].size; offset += size) {
			size = MIN(64 * 1024, dump_header.ram_segs[i].size - offset);
			error = (*dump)(dumpdev, block,
			    (caddr_t)PHYS_TO_DMAP(dump_header.ram_segs[i].start + offset), size);
			if (error)
				break;
			block += btodb(size);
		}
	}
	if (error)
		printf("crash dump failed: error %d\n", error);
	else
		printf("crash dump complete\n");
}
