/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_SIGNAL_H_
#define _MACHINE_SIGNAL_H_
#include <sys/cdefs.h>

typedef int sig_atomic_t;

#if __BSD_VISIBLE || __XPG_VISIBLE >= 420
#include <sys/_types.h>

/* Provisional port ABI. No kernel privilege bits are exposed. */
struct sigcontext {
    int sc_unused;
    int sc_mask;
    __register_t sc_regs[32];
    __register_t sc_pc;
    __uint64_t sc_f[32];
    __uint64_t sc_fcc;
    __uint32_t sc_fcsr;
    __uint32_t sc_flags;
    long sc_cookie;
    __uint64_t sc_upper[32][3];
};
#define SC_FPU 0x01
#endif
#endif
