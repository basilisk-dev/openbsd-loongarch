/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_ASM_H_
#define _MACHINE_ASM_H_
#define _C_LABEL(x) x
#define _ASM_LABEL(x) x
#define _ENTRY_NB(x) .text; .p2align 2; .type x,@function; x:
#define _ENTRY(x) .globl x; _ENTRY_NB(x)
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
/* The caller reserves reg (not t0) for the cookie; CHECK also clobbers t0.
 * Neither register may be an argument/result register, sp, or ra.
 * Non-leaf functions must preserve both the cookie and their incoming ra.
 */
#define _RETGUARD_NAME(x) __retguard_ ## x
#define RETGUARD_CALC_COOKIE(reg) xor reg, reg, $ra
#define RETGUARD_LOAD_RANDOM(x,reg) \
    pcalau12i reg, %pc_hi20(_RETGUARD_NAME(x)); \
    ld.d reg, reg, %pc_lo12(_RETGUARD_NAME(x))
#define RETGUARD_SYMBOL(x) \
    .ifndef _RETGUARD_NAME(x); \
    .hidden _RETGUARD_NAME(x); \
    .type _RETGUARD_NAME(x),@object; \
    .pushsection .openbsd.randomdata.retguard,"aw",@progbits; \
    .weak _RETGUARD_NAME(x); .p2align 3; \
    _RETGUARD_NAME(x):; .dword 0; \
    .size _RETGUARD_NAME(x),8; .popsection; .endif
#define RETGUARD_SETUP(x,reg) \
    RETGUARD_SYMBOL(x); \
    RETGUARD_LOAD_RANDOM(x,reg); RETGUARD_CALC_COOKIE(reg)
#define RETGUARD_CHECK(x,reg) \
    RETGUARD_CALC_COOKIE(reg); RETGUARD_LOAD_RANDOM(x,$t0); \
    beq reg, $t0, 66f; break 1; 66:
#define RETGUARD_PUSH(reg) addi.d $sp, $sp, -16; st.d reg, $sp, 0
#define RETGUARD_POP(reg) ld.d reg, $sp, 0; addi.d $sp, $sp, 16
#else
#define RETGUARD_CALC_COOKIE(reg)
#define RETGUARD_LOAD_RANDOM(x,reg)
#define RETGUARD_SYMBOL(x)
#define RETGUARD_SETUP(x,reg)
#define RETGUARD_CHECK(x,reg)
#define RETGUARD_PUSH(reg)
#define RETGUARD_POP(reg)
#endif
#endif
