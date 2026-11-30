/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_PROFILE_H_
#define _MACHINE_PROFILE_H_
#ifdef _KERNEL
#ifdef GPROF
#error "LoongArch kernel profiling entry is not implemented"
#endif
#else
/* Clang passes the caller PC in a0 using the normal function-call ABI.
 * The return address of this call identifies the instrumented function.
 */
#define _MCOUNT_DECL static void __loongarch_mcount
#define MCOUNT __asm__( \
    ".text\n.p2align 2\n.globl _mcount\n.type _mcount,@function\n" \
    "_mcount:\n" \
    "addi.d $sp, $sp, -16\n" \
    "st.d $ra, $sp, 8\n" \
    "move $a1, $ra\n" \
    "bl __loongarch_mcount\n" \
    "ld.d $ra, $sp, 8\n" \
    "addi.d $sp, $sp, 16\n" \
    "jr $ra\n.size _mcount, .-_mcount\n");
#endif
#endif
