/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_KCORE_H_
#define _MACHINE_KCORE_H_
#include <sys/kcore.h>
#define LOONGARCH_KCORE_VERSION 1
#define NPHYS_RAM_SEGS 32
/* RAM segments are page-aligned, sorted, and concatenated in the dump. */
typedef struct cpu_kcore_hdr {
	u_int32_t version;
	u_int32_t page_shift;
	u_int64_t pgdir_pa;
	u_int32_t nram_segs;
	u_int32_t reserved;
	phys_ram_seg_t ram_segs[NPHYS_RAM_SEGS];
} cpu_kcore_hdr_t;
#ifdef _KERNEL
int loongarch_pa_is_ram(paddr_t, psize_t);
#endif
#endif
