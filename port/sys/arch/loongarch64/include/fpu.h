/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_FPU_H_
#define _MACHINE_FPU_H_
#define FP_FCC 256
#define FP_FCSR 264
#define FP_PAD 268
#define FP_UPPER 272
#define FP_SIZE 1040
#define FCSR_MASK 0x1f1f031fU
#define FCC_MASK 0x0101010101010101ULL
#ifndef _LOCORE
#include <machine/reg.h>
void loongarch_fp_save(struct fpreg *);
void loongarch_fp_load(const struct fpreg *);
#endif
#endif
