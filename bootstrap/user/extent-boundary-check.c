/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/extent.h>
#include <errno.h>
#include <limits.h>
#include <stdio.h>

int
main(void)
{
	struct extent *ex;
	u_long result;
	int error;

	ex = extent_create("reserved-tail", 0, ULONG_MAX, 0, NULL, 0,
	    EX_FILLED);
	if (ex == NULL || extent_free(ex, 0x40000000, 0x2000000, 0))
		return 1;
	error = extent_alloc_subregion(ex, 0x100000000UL, (1UL << 48) - 1,
	    0x4000, 0x4000, 0, 0, 0, &result);
	if (error != EAGAIN) {
		printf("reserved-tail: expected EAGAIN, got %d\n", error);
		return 1;
	}
	if (extent_alloc_subregion(ex, 0, 0xffffffff, 0x4000, 0x4000,
	    0, 0, 0, &result) || result != 0x40000000)
		return 1;
	extent_destroy(ex);

	ex = extent_create("alignment-wrap", 0, ULONG_MAX, 0, NULL, 0,
	    EX_FILLED);
	if (ex == NULL || extent_free(ex, ULONG_MAX - 0x7ff, 0x800, 0))
		return 1;
	error = extent_alloc_subregion(ex, ULONG_MAX - 0xfff, ULONG_MAX,
	    0x1000, 0x1000, 0, 0, 0, &result);
	if (error != EAGAIN) {
		printf("alignment-wrap: expected EAGAIN, got %d\n", error);
		return 1;
	}
	if (extent_alloc_subregion(ex, ULONG_MAX - 0x7ff, ULONG_MAX,
	    0x800, 1, 0, 0, 0, &result) || result != ULONG_MAX - 0x7ff)
		return 1;
	extent_destroy(ex);
	puts("EXTENT_BOUNDARY_OK: reserved tail, alignment wrap, retained free space");
	return 0;
}
