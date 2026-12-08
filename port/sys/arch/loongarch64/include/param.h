/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_PARAM_H_
#define _MACHINE_PARAM_H_

#define _MACHINE loongarch64
#define MACHINE "loongarch64"
#define _MACHINE_ARCH loongarch64
#define MACHINE_ARCH "loongarch64"
/* Provisional port-local kcore machine ID, pending upstream allocation. */
#define MID_MACHINE 162
#define PAGE_SHIFT 12
#define PAGE_SIZE (1 << PAGE_SHIFT)
#define PAGE_MASK (PAGE_SIZE - 1)

#ifdef _KERNEL
#define NBPG PAGE_SIZE
#define PGSHIFT PAGE_SHIFT
#define PGOFSET PAGE_MASK
#define UPAGES 6
#define USPACE (UPAGES * PAGE_SIZE)
#define USPACE_ALIGN 0
#define __HAVE_USPACE_GUARD
#define NMBCLUSTERS (64 * 1024)
#ifndef MSGBUFSIZE
#define MSGBUFSIZE (16 * PAGE_SIZE)
#endif
#define STACKALIGNBYTES 15
#define STACKALIGN(p) ((unsigned long)(p) & ~STACKALIGNBYTES)
#define __HAVE_FDT
#define __HAVE_ACPI
#ifndef _LOCORE
#include <machine/cpu.h>
#endif
#endif
#endif
