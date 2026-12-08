/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/errno.h>
#include <machine/acpi_boot.h>

/* ACPI 6.5 MADT types 17..23 contain unaligned little-endian fields. */
static uint64_t
acpi_value(const uint8_t *p, unsigned int bytes)
{
	uint64_t value = 0;
	unsigned int i;
	for (i = 0; i < bytes; i++)
		value |= (uint64_t)p[i] << (i * 8);
	return value;
}

static int
acpi_table_valid(const uint8_t *p, size_t size, const char *signature)
{
	uint8_t sum = 0;
	size_t i;
	if (size < 44 || size > 1024 * 1024 ||
	    memcmp(p, signature, 4) != 0 || acpi_value(p + 4, 4) != size)
		return EINVAL;
	for (i = 0; i < size; i++)
		sum += p[i];
	return sum == 0 ? 0 : EINVAL;
}

int
loongarch_acpi_madt(const void *data, size_t size, struct la_acpi_topology *out)
{
	const uint8_t *p = data, *r;
	static const uint8_t lengths[] = {15, 23, 21, 13, 19, 17, 14};
	struct la_acpi_controller *c;
	struct la_acpi_core *core;
	size_t offset;
	unsigned int type, length, i;

	memset(out, 0, sizeof(*out));
	if (acpi_table_valid(p, size, "APIC"))
		return EINVAL;
	for (offset = 44; offset < size; offset += length) {
		if (size - offset < 2)
			return EINVAL;
		r = p + offset;
		type = r[0]; length = r[1];
		if (length < 2 || length > size - offset)
			return EINVAL;
		if (type < 17 || type > 23) {
			out->unknown++;
			continue;
		}
		if (length < lengths[type - 17])
			return EINVAL;
		if (r[2] != 1)
			return EOPNOTSUPP;
		if (type == 17) {
			if (out->ncores == LA_ACPI_MAX_CORES)
				return E2BIG;
			core = &out->cores[out->ncores];
			core->uid = acpi_value(r + 3, 4);
			core->id = acpi_value(r + 7, 4);
			core->flags = acpi_value(r + 11, 4);
			for (i = 0; i < out->ncores; i++)
				if (out->cores[i].uid == core->uid ||
				    out->cores[i].id == core->id)
					return EINVAL;
			out->ncores++;
			continue;
		}
		if (out->ncontrollers == LA_ACPI_MAX_CONTROLLERS)
			return E2BIG;
		c = &out->controllers[out->ncontrollers++];
		c->type = type;
		if (type == 20) {
			c->cascade[0] = r[3]; c->node = r[4];
			c->node_map = acpi_value(r + 5, 8);
			continue;
		}
		c->address = acpi_value(r + 3, 8);
		if (type == 21) {
			c->start = acpi_value(r + 11, 4);
			c->count = acpi_value(r + 15, 4);
			if (c->count == 0 || c->count - 1 > UINT32_MAX - c->start)
				return EINVAL;
			continue;
		}
		c->size = acpi_value(r + 11, 2);
		switch (type) {
		case 18:
			memcpy(c->cascade, r + 13, 2);
			c->map[0] = acpi_value(r + 15, 4);
			c->map[1] = acpi_value(r + 19, 4);
			break;
		case 19:
			memcpy(c->cascade, r + 13, 8);
			break;
		case 22:
			c->id = acpi_value(r + 13, 2);
			c->gsi_base = acpi_value(r + 15, 2);
			break;
		case 23:
			c->cascade[0] = r[13];
			break;
		}
	}
	return 0;
}

int
loongarch_acpi_mcfg(const void *data, size_t size, struct la_acpi_pci *out)
{
	const uint8_t *p = data, *r;
	struct la_acpi_ecam *e, *previous;
	size_t offset;
	unsigned int i;

	memset(out, 0, sizeof(*out));
	if (acpi_table_valid(p, size, "MCFG") || (size - 44) % 16)
		return EINVAL;
	for (offset = 44; offset < size; offset += 16) {
		if (out->nentries == LA_ACPI_MAX_ECAM)
			return E2BIG;
		r = p + offset;
		e = &out->entries[out->nentries];
		e->base = acpi_value(r, 8);
		e->segment = acpi_value(r + 8, 2);
		e->first = r[10]; e->last = r[11];
		if (acpi_value(r + 12, 4) != 0 || e->first > e->last ||
		    (e->base & ((1UL << 20) - 1)) ||
		    e->base > UINT64_MAX - (((uint64_t)e->last + 1) << 20))
			return EINVAL;
		for (i = 0; i < out->nentries; i++) {
			previous = &out->entries[i];
			if (e->segment == previous->segment &&
			    e->first <= previous->last && e->last >= previous->first)
				return EINVAL;
		}
		out->nentries++;
	}
	return 0;
}
