/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/errno.h>
#include <machine/acpi_boot.h>

#define ACPI_HEADER_SIZE 36
#define ACPI_TABLE_MAX (1024 * 1024)
#define ACPI_ROOT_MAX 256
#define ACPI_PHYS_LIMIT (1ULL << 48)

static uint64_t
value(const uint8_t *p, unsigned int n)
{
	uint64_t v = 0;
	unsigned int i;
	for (i = 0; i < n; i++)
		v |= (uint64_t)p[i] << (8 * i);
	return v;
}

static int
checksum(const uint8_t *p, size_t n)
{
	uint8_t sum = 0;
	while (n--)
		sum += *p++;
	return sum == 0;
}

static const uint8_t *
map(la_acpi_map_fn fn, void *arg, uint64_t pa, size_t n)
{
	if (!pa || pa >= ACPI_PHYS_LIMIT || !n || n > ACPI_PHYS_LIMIT - pa)
		return NULL;
	return fn(arg, pa, n);
}

static const uint8_t *
table(la_acpi_map_fn fn, void *arg, uint64_t pa, size_t *size)
{
	const uint8_t *p = map(fn, arg, pa, ACPI_HEADER_SIZE);
	if (p == NULL)
		return NULL;
	*size = value(p + 4, 4);
	if (*size < ACPI_HEADER_SIZE || *size > ACPI_TABLE_MAX)
		return NULL;
	p = map(fn, arg, pa, *size);
	return p != NULL && checksum(p, *size) ? p : NULL;
}

int
loongarch_acpi_find(uint64_t rsdp, la_acpi_map_fn fn, void *arg,
    struct la_acpi_tables *out)
{
	const uint8_t *p, *root;
	struct la_acpi_table *target;
	uint64_t pa;
	size_t size, root_size, offset;
	unsigned int width = 4;

	memset(out, 0, sizeof(*out));
	p = map(fn, arg, rsdp, 20);
	if (p == NULL || memcmp(p, "RSD PTR ", 8) || !checksum(p, 20))
		return EINVAL;
	pa = value(p + 16, 4);
	if (p[15] >= 2) {
		p = map(fn, arg, rsdp, 36);
		if (p == NULL)
			return EINVAL;
		size = value(p + 20, 4);
		if (size < 36 || size > 4096)
			return EINVAL;
		p = map(fn, arg, rsdp, size);
		if (p == NULL || !checksum(p, size))
			return EINVAL;
		if (value(p + 24, 8)) {
			pa = value(p + 24, 8);
			width = 8;
		}
	}
	root = table(fn, arg, pa, &root_size);
	if (root == NULL || memcmp(root, width == 8 ? "XSDT" : "RSDT", 4) ||
	    (root_size - ACPI_HEADER_SIZE) % width)
		return EINVAL;
	if ((root_size - ACPI_HEADER_SIZE) / width > ACPI_ROOT_MAX)
		return E2BIG;
	out->root.address = pa;
	out->root.size = root_size;
	for (offset = ACPI_HEADER_SIZE; offset < root_size; offset += width) {
		pa = value(root + offset, width);
		p = map(fn, arg, pa, ACPI_HEADER_SIZE);
		if (p == NULL)
			return EINVAL;
		target = NULL;
		if (!memcmp(p, "APIC", 4)) target = &out->madt;
		if (!memcmp(p, "MCFG", 4)) target = &out->mcfg;
		if (!memcmp(p, "FACP", 4)) target = &out->fadt;
		if (!memcmp(p, "SPCR", 4)) target = &out->spcr;
		if (target == NULL)
			continue;
		if (target->address || table(fn, arg, pa, &size) == NULL)
			return EINVAL;
		target->address = pa;
		target->size = size;
	}
	return out->madt.address && out->fadt.address ? 0 : ENOENT;
}

int
loongarch_acpi_efi_range(const void *data, size_t length, size_t stride,
    uint64_t pa, size_t size)
{
	const uint8_t *p = data;
	uint64_t start, end, pages, covered, next, limit;
	size_t offset;
	unsigned int type;

	if (data == NULL || stride < 40 || stride > 4096 || !length ||
	    length > ACPI_TABLE_MAX || length % stride || !size ||
	    pa >= ACPI_PHYS_LIMIT || size > ACPI_PHYS_LIMIT - pa)
		return 0;
	limit = pa + size;
	for (covered = pa; covered < limit; covered = next) {
		next = covered;
		for (offset = 0; offset < length; offset += stride) {
			type = value(p + offset, 4);
			/* ACPI reclaim and NVS are retained by memory.c. */
			if (type != 9 && type != 10)
				continue;
			start = value(p + offset + 8, 8);
			pages = value(p + offset + 24, 8);
			if ((start & 4095) || start >= ACPI_PHYS_LIMIT ||
			    pages > (ACPI_PHYS_LIMIT - start) / 4096)
				return 0;
			end = start + pages * 4096;
			if (start <= covered && end > next)
				next = end;
		}
		if (next == covered)
			return 0;
	}
	return 1;
}
