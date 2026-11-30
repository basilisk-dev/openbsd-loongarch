/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <loongarchreg.h>
.section .text.entry,"ax",@progbits
.globl _start
_start:
    /* Identity window keeps this probe executable in mapped mode. */
    ori $t0, $zero, 0x11
    csrwr $t0, LA_CSR_DMW0
    ori $t0, $zero, LA_CRMD_PG
    ori $t1, $zero, LA_CRMD_PG | LA_CRMD_DA
    csrxchg $t0, $t1, LA_CSR_CRMD
    ibar 0
#ifdef TEST_RESET
    bl loongarch_virt_reset
#else
    bl loongarch_virt_powerdown
#endif
1:
    b 1b
