/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/mman.h>
#include <sys/swap.h>
#include <sys/sysctl.h>
#include <err.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#define MIB (1024ULL * 1024)

static uint64_t
swap_bytes(uint64_t *capacity)
{
	struct swapent *entries;
	uint64_t used = 0;
	int count, n, i;

	count = swapctl(SWAP_NSWAP, NULL, 0);
	if (count <= 0 || count > 64)
		errx(1, "unexpected swap device count: %d", count);
	entries = calloc(count, sizeof(*entries));
	if (entries == NULL)
		err(1, "calloc");
	n = swapctl(SWAP_STATS, entries, count);
	if (n != count)
		errx(1, "swap inventory changed");
	*capacity = 0;
	for (i = 0; i < count; i++) {
		if (!(entries[i].se_flags & SWF_ENABLE))
			continue;
		if (entries[i].se_inuse < 0 || entries[i].se_nblks < entries[i].se_inuse)
			errx(1, "invalid swap accounting");
		used += (uint64_t)entries[i].se_inuse * 512;
		*capacity += (uint64_t)entries[i].se_nblks * 512;
	}
	free(entries);
	return used;
}

static uint64_t
pattern(size_t page, unsigned slot, unsigned generation)
{
	return ((uint64_t)page * UINT64_C(0x9e3779b97f4a7c15)) ^
	    ((uint64_t)slot << 48) ^ ((uint64_t)generation << 24) ^
	    UINT64_C(0x87654321abcdef09);
}

int
main(void)
{
	int mib[2] = { CTL_HW, HW_PHYSMEM64 };
	uint64_t phys, capacity, before, after, peak;
	size_t size = sizeof(phys), bytes, pages, i, page;
	long pagesize = sysconf(_SC_PAGESIZE);
	volatile uint64_t *memory, *words;
	unsigned slot, pass;

	if (sysctl(mib, 2, &phys, &size, NULL, 0) == -1)
		err(1, "hw.physmem");
	if (size != sizeof(phys) || phys < 512*MIB || phys > 4096*MIB ||
	    pagesize < 4096 || pagesize > 65536)
		errx(1, "test requires a 512 MiB to 4 GiB guest");
	bytes = (phys + phys/8) / pagesize * pagesize;
	pages = bytes / pagesize;
	before = swap_bytes(&capacity);
	if (capacity < before || bytes + 512*MIB > phys + capacity - before)
		errx(1, "insufficient free swap for bounded test");
	memory = mmap(NULL, bytes, PROT_READ | PROT_WRITE,
	    MAP_PRIVATE | MAP_ANON, -1, 0);
	if (memory == MAP_FAILED)
		err(1, "mmap");
	printf("SWAP_PRESSURE_ALLOC: %zu bytes, physical %llu\n", bytes,
	    (unsigned long long)phys);
	fflush(stdout);
	for (i = 0; i < pages; i++) {
		words = memory + i * (pagesize / sizeof(*memory));
		for (slot = 0; slot < 8; slot++)
			words[slot * (pagesize / 64)] = pattern(i, slot, 1);
	}
	peak = swap_bytes(&capacity);
	for (pass = 1; pass <= 2; pass++) {
		for (i = 0; i < pages; i++) {
			page = pass == 1 ? pages - 1 - i : i;
			words = memory + page * (pagesize / sizeof(*memory));
			for (slot = 0; slot < 8; slot++) {
				if (words[slot * (pagesize / 64)] != pattern(page, slot, pass))
					errx(1, "data mismatch: pass %u page %zu slot %u", pass, page, slot);
				words[slot * (pagesize / 64)] = pattern(page, slot, pass + 1);
			}
		}
		after = swap_bytes(&capacity);
		if (after > peak) peak = after;
		printf("SWAP_PRESSURE_PASS: %u, swap bytes %llu\n", pass,
		    (unsigned long long)after);
		fflush(stdout);
	}
	if (peak <= before || peak - before < 32*MIB)
		errx(1, "test did not demonstrate increased swap use");
	if (munmap((void *)memory, bytes) == -1)
		err(1, "munmap");
	printf("SWAP_PRESSURE_OK: baseline %llu, peak %llu\n",
	    (unsigned long long)before, (unsigned long long)peak);
	return 0;
}
