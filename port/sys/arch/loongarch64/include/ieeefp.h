/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_IEEEFP_H_
#define _MACHINE_IEEEFP_H_
typedef int fp_except;
#define FP_X_INV 0x10
#define FP_X_DZ  0x08
#define FP_X_OFL 0x04
#define FP_X_UFL 0x02
#define FP_X_IMP 0x01
/* These values match FCSR0.RM. */
typedef enum { FP_RN=0, FP_RZ=1, FP_RP=2, FP_RM=3 } fp_rnd;
#endif
