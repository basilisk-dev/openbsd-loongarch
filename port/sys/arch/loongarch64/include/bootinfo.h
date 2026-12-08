/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _LOONGARCH64_BOOTINFO_H_
#define _LOONGARCH64_BOOTINFO_H_

#define LOONGARCH_BOOTINFO_MAGIC 0x4c414f4253444546
#define LOONGARCH_BOOTINFO_VERSION 5
/* Native expanded kernels may carry more than 16 MiB of ELF symbols. */
#define LOONGARCH_BOOTINFO_SYMBOLS_MAX (64UL * 1024 * 1024)

#ifndef _LOCORE
#include <sys/types.h>

/* GOP's current linear 32-bit mode; stride is in bytes, masks are native LE. */
struct loongarch_bootfb {
	uint64_t address, size;
	uint32_t width, height, stride;
	uint32_t red, green, blue;
};

static inline int
loongarch_bootfb_valid(const struct loongarch_bootfb *fb)
{
	uint32_t masks[3] = {fb->red, fb->green, fb->blue}, mask;
	unsigned int i;
	if (!fb->address || fb->address >= (1ULL << 48) ||
	    fb->size > (1ULL << 48) - fb->address ||
	    fb->width < 8 || fb->width > 16384 ||
	    fb->height < 16 || fb->height > 16384 ||
	    fb->stride < fb->width * 4 || (fb->stride & 3) ||
	    (uint64_t)fb->stride * fb->height > fb->size ||
	    fb->size > 512ULL * 1024 * 1024 ||
	    (fb->red & fb->green) || (fb->red & fb->blue) ||
	    (fb->green & fb->blue))
		return 0;
	for (i = 0; i < 3; i++) {
		mask = masks[i];
		if (!mask)
			return 0;
		while (!(mask & 1))
			mask >>= 1;
		if (mask != 255)
			return 0;
	}
	return 1;
}

/* All pointers are physical addresses. The loader retains these allocations. */
struct loongarch_bootinfo {
	uint64_t magic;
	uint32_t version;
	uint32_t size;
	uint64_t memory_map;
	uint64_t memory_map_size;
	uint64_t descriptor_size;
	uint64_t acpi_rsdp;
	uint64_t system_table;
	uint64_t fdt;
	uint64_t fdt_size;
	uint64_t random_seeded;
	uint8_t bootduid[8];
	char cmdline[256];
	uint64_t symbols;
	uint64_t symbols_size;
	struct loongarch_bootfb framebuffer;
};

/* UEFI memory descriptor prefix; firmware may append fields to each entry. */
struct loongarch_efi_memory {
	uint32_t type;
	uint32_t pad;
	uint64_t physical_start;
	uint64_t virtual_start;
	uint64_t pages;
	uint64_t attributes;
};
#endif /* !_LOCORE */
#endif
