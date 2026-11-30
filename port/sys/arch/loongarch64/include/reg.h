/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_REG_H_
#define _MACHINE_REG_H_
#include <sys/types.h>

struct reg {
    uint64_t r_regs[32];
    uint64_t r_pc;
};

/* Scalar lanes followed by the upper three 64-bit lanes of each vector. */
struct fpreg {
    uint64_t fp_f[32];
    uint64_t fp_fcc;             /* eight condition codes, one bit per byte */
    uint32_t fp_fcsr;
    uint32_t fp_pad;
    uint64_t fp_upper[32][3];
};
#endif
