/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "assym.h"
#include <sys/syscall.h>

/* Position independent: copied into the randomized user signal page. */
.section .rodata
.balign 4
.globl sigcode
sigcode:
    addi.d $a0, $sp, SIGFRAME_SC
    ori $t0, $zero, SYS_sigreturn
.globl sigcodecall
sigcodecall:
    syscall 0
.globl sigcoderet
sigcoderet:
    break 0
.globl esigcode
esigcode:
.globl sigfill
sigfill:
    break 0
esigfill:
.globl sigfillsiz
sigfillsiz:
    .word esigfill - sigfill
