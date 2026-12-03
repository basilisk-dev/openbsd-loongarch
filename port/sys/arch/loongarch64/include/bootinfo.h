/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _LOONGARCH64_BOOTINFO_H_
#define _LOONGARCH64_BOOTINFO_H_

#define LOONGARCH_BOOTINFO_MAGIC 0x4c414f4253444546
#define LOONGARCH_BOOTINFO_VERSION 4
/* Native expanded kernels may carry more than 16 MiB of ELF symbols. */
#define LOONGARCH_BOOTINFO_SYMBOLS_MAX (64UL * 1024 * 1024)

#ifndef _LOCORE
#include <sys/types.h>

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
