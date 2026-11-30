/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/syscall.h>
#define DL_SYSCALL(n) \
    .text; .p2align 2; .globl _dl_ ## n; .hidden _dl_ ## n; \
    .type _dl_ ## n,@function; \
_dl_ ## n:; \
    li.w $t0, SYS_ ## n; \
99: syscall 0; \
    beqz $t0, 1f; \
    sub.d $a0, $zero, $a0; \
1: jr $ra; \
    .size _dl_ ## n, .-_dl_ ## n; \
    .pushsection .openbsd.syscalls,"",@progbits; \
    .p2align 2; .long 99b; .long SYS_ ## n; .popsection
