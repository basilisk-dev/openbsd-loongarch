/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_ASM_H_
#define _MACHINE_ASM_H_
#define _C_LABEL(x) x
#define _ASM_LABEL(x) x
#define _ENTRY_NB(x) .text; .p2align 2; .type x,@function; x:
#define ENTRY(x) .globl x; _ENTRY_NB(x)
#define ENTRY_NP(x) ENTRY(x)
#define ENTRY_NB(x) _ENTRY_NB(x)
#define ASENTRY(x) ENTRY(x)
#define ASENTRY_NP(x) ENTRY(x)
#define END(x) .size x, . - x
#define STRONG_ALIAS(alias,sym) .global alias; alias = sym
#define WEAK_ALIAS(alias,sym) .weak alias; alias = sym
#if defined(PROF) || defined(GPROF)
#error LoongArch assembly profiling is not implemented
#endif
#ifdef _RET_PROTECTOR
#error LoongArch assembly retguard is not implemented
#endif
#define RETGUARD_SETUP(x,reg)
#define RETGUARD_CHECK(x,reg)
#endif
