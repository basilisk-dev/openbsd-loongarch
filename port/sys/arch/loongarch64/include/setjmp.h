/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_SETJMP_H_
#define _MACHINE_SETJMP_H_
/* 64-bit slots: flags, sp, ra, fp, s0-s8, fs0-fs7, FCSR, mask, spare. */
#define _JBLEN 24
#define _JB_SIGMASK 22
#endif
