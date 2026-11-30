/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_VMPARAM_H_
#define _MACHINE_VMPARAM_H_
/* Target layout: 4 KiB pages, four 9-bit page-table indices, 48-bit VA. */
#define VM_MIN_ADDRESS ((vaddr_t)PAGE_SIZE)
#define VM_MAX_ADDRESS 0xffffffffffffffffUL
#define VM_MAXUSER_ADDRESS 0x0000800000000000UL
#define VM_MIN_KERNEL_ADDRESS 0xffff800000000000UL
#define VM_MAX_KERNEL_ADDRESS 0xffff800800000000UL
#define KERNBASE (VM_MIN_KERNEL_ADDRESS + 0x200000UL)
/* PLV0-only direct windows: coherent cached RAM and uncached MMIO. */
#define DMAP_MIN_ADDRESS 0x9000000000000000UL
#define DMAP_MAX_ADDRESS 0x9001000000000000UL
#define IO_DMAP_BASE 0x8000000000000000UL
#define USRSTACK VM_MAXUSER_ADDRESS
#define VM_MIN_STACK_ADDRESS (VM_MAXUSER_ADDRESS * 3 / 4)
#ifndef MAXTSIZ
#define MAXTSIZ (1UL << 30)
#endif
#ifndef DFLDSIZ
#define DFLDSIZ (128UL << 20)
#endif
#ifndef MAXDSIZ
#define MAXDSIZ (16UL << 30)
#endif
#ifndef BRKSIZ
#define BRKSIZ (1UL << 30)
#endif
#ifndef DFLSSIZ
#define DFLSSIZ (128UL << 20)
#endif
#ifndef MAXSSIZ
#define MAXSSIZ (1UL << 30)
#endif
#define STACKGAP_RANDOM (256 * 1024)
#ifndef SHMMAXPGS
#define SHMMAXPGS 1024
#endif
#define USRIOSIZE 300
#define VM_PHYS_SIZE (USRIOSIZE * PAGE_SIZE)
#define VM_PHYSSEG_MAX 32
#define VM_PHYSSEG_STRAT VM_PSTRAT_BSEARCH
#define VM_PHYSSEG_NOADD
#endif
