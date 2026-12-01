/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_ASM_H_
#define _MACHINE_ASM_H_
#define _C_LABEL(x) x
#define _ASM_LABEL(x) x
#define _ENTRY_NB(x) .text; .p2align 2; .type x,@function; x:
#define _ENTRY(x) .globl x; _ENTRY_NB(x)
#if (defined(PROF) || defined(GPROF)) && defined(_KERNEL)
#error LoongArch kernel assembly profiling is not implemented
#endif
#if defined(PROF) || defined(GPROF)
/* _mcount preserves argument registers; pass the caller PC in a0. */
#define _PROF_PROLOGUE \
    addi.d $sp, $sp, -16; \
    st.d $a0, $sp, 0; st.d $ra, $sp, 8; \
    move $a0, $ra; bl _mcount; \
    ld.d $a0, $sp, 0; ld.d $ra, $sp, 8; \
    addi.d $sp, $sp, 16
#else
#define _PROF_PROLOGUE
#endif
#define ENTRY(x) _ENTRY(x); _PROF_PROLOGUE
#define ENTRY_NP(x) _ENTRY(x)
#define ENTRY_NB(x) _ENTRY_NB(x); _PROF_PROLOGUE
#define ASENTRY(x) ENTRY(x)
#define ASENTRY_NP(x) _ENTRY(x)
#define END(x) .size x, . - x
#define STRONG_ALIAS(alias,sym) .global alias; alias = sym
#define WEAK_ALIAS(alias,sym) .weak alias; alias = sym
#ifdef _RET_PROTECTOR
#error LoongArch assembly retguard is not implemented
#endif
#define RETGUARD_SETUP(x,reg)
#define RETGUARD_CHECK(x,reg)
#endif
