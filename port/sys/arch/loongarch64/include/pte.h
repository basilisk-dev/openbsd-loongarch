/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_PTE_H_
#define _MACHINE_PTE_H_

/* Leaf entries match TLBELO. Directory entries contain only physical pointers.
 * An absent directory is zero; every table occupies one aligned 4 KiB page.
 */
#define LA_PTE_V       0x001UL
#define LA_PTE_D       0x002UL
#define LA_PTE_PLV0    0x000UL
#define LA_PTE_PLV3    0x00cUL
#define LA_PTE_MAT_SUC 0x000UL
#define LA_PTE_MAT_CC  0x010UL
/* Software presence is independent of hardware V (reference tracking).
 * Bits 7..11 and 60 are stripped before writing a leaf to a TLB CSR. */
#define LA_PTE_READ    0x080UL
#define LA_PTE_WRITE   0x400UL
#define LA_PTE_EXEC    0x800UL
#define LA_PTE_MANAGED (1UL << 60)
#define LA_PTE_PRESENT 0x100UL
#define LA_PTE_WIRED   0x200UL
#define LA_PTE_G       0x040UL
#define LA_PTE_PA_MASK 0x0000fffffffff000UL
#define LA_PTE_NR      (1UL << 61)
#define LA_PTE_NX      (1UL << 62)
#define LA_PTE_RPLV    (1UL << 63)
#define LA_PT_ENTRIES  512
#define LA_PT_SHIFT    12
#define LA_PT_INDEX(va, level) (((va) >> (12 + 9 * (level))) & 511)

#ifndef _LOCORE
#include <sys/types.h>
typedef uint64_t pt_entry_t;
#endif
#endif
