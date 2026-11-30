/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "loongarchreg.h"
.text
.balign 4
.globl loongarch_idle_wait
.type loongarch_idle_wait, @function
loongarch_idle_wait:
    dbar 0
    ori $t0, $zero, LA_CRMD_IE
    csrxchg $t0, $t0, LA_CSR_CRMD
.globl loongarch_idle_instruction
loongarch_idle_instruction:
    idle 0
.globl loongarch_idle_resume
loongarch_idle_resume:
    ret
.size loongarch_idle_wait, .-loongarch_idle_wait
