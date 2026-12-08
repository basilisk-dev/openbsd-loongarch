/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _LOONGARCH64_ACPI_BOOT_H_
#define _LOONGARCH64_ACPI_BOOT_H_
#include <sys/types.h>

/* Bounded, allocation-free discovery before the MI ACPI namespace attaches.
 * Addresses and interrupt routes below are firmware values, never defaults.
 */
#define LA_ACPI_MAX_CORES 64
#define LA_ACPI_MAX_CONTROLLERS 32
#define LA_ACPI_MAX_ECAM 16
struct la_acpi_core {
	uint32_t uid, id, flags;
};
struct la_acpi_controller {
	uint8_t type, cascade[8], node;
	uint64_t address, node_map;
	uint32_t size, map[2], start, count, id, gsi_base;
};
struct la_acpi_topology {
	unsigned int ncores, ncontrollers, unknown;
	struct la_acpi_core cores[LA_ACPI_MAX_CORES];
	struct la_acpi_controller controllers[LA_ACPI_MAX_CONTROLLERS];
};
struct la_acpi_ecam {
	uint64_t base;
	uint16_t segment;
	uint8_t first, last;
};
struct la_acpi_pci {
	unsigned int nentries;
	struct la_acpi_ecam entries[LA_ACPI_MAX_ECAM];
};

/* Zero on success, errno on invalid/unsupported tables. Discard output on
 * error. Successful decoding alone does not qualify controller support.
 */
int loongarch_acpi_madt(const void *, size_t, struct la_acpi_topology *);
int loongarch_acpi_mcfg(const void *, size_t, struct la_acpi_pci *);
#endif
