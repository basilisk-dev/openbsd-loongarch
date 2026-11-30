/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _LOCORE
#define _LOCORE
#endif
#include "frame.h"
#include "assym.h"
.text
.globl loongarch_switch_stack
.type loongarch_switch_stack, @function
loongarch_switch_stack:
    beqz $a0, 1f
    addi.d $sp, $sp, -SF_SIZE
    st.d $ra, $sp, SF_RA
    st.d $fp, $sp, SF_FP
    st.d $s0, $sp, SF_S(0)
    st.d $s1, $sp, SF_S(1)
    st.d $s2, $sp, SF_S(2)
    st.d $s3, $sp, SF_S(3)
    st.d $s4, $sp, SF_S(4)
    st.d $s5, $sp, SF_S(5)
    st.d $s6, $sp, SF_S(6)
    st.d $s7, $sp, SF_S(7)
    st.d $s8, $sp, SF_S(8)
    st.d $sp, $a0, PCB_SP
1:
    ld.d $sp, $a1, PCB_SP
    ld.d $ra, $sp, SF_RA
    ld.d $fp, $sp, SF_FP
    ld.d $s0, $sp, SF_S(0)
    ld.d $s1, $sp, SF_S(1)
    ld.d $s2, $sp, SF_S(2)
    ld.d $s3, $sp, SF_S(3)
    ld.d $s4, $sp, SF_S(4)
    ld.d $s5, $sp, SF_S(5)
    ld.d $s6, $sp, SF_S(6)
    ld.d $s7, $sp, SF_S(7)
    ld.d $s8, $sp, SF_S(8)
    addi.d $sp, $sp, SF_SIZE
    ret
.size loongarch_switch_stack, .-loongarch_switch_stack
