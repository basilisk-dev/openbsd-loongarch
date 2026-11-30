/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "loongarchreg.h"
.text
.globl probe_user
.type probe_user, @function
probe_user:
    addi.d $sp, $sp, -16
    st.d $ra, $sp, 0
    la.pcrel $t0, probe_kernel_sp
    st.d $sp, $t0, 0
    move $t0, $sp
    csrwr $t0, LA_CSR_KSAVE0
    la.pcrel $t0, user_code
    csrwr $t0, LA_CSR_ERA
    addi.d $t0, $zero, 3
    csrwr $t0, LA_CSR_PRMD
    la.pcrel $sp, probe_user_stack_top
    ertn
user_code:
    addi.d $sp, $sp, -16
    addi.d $a7, $zero, 1
    syscall 0
    /* Must raise IPE at PLV3 and return to the next instruction. */
    csrrd $t0, LA_CSR_CRMD
    addi.d $sp, $sp, 16
    addi.d $a7, $zero, 2
    syscall 0
    b .
.globl probe_user_return
probe_user_return:
    ld.d $ra, $sp, 0
    addi.d $sp, $sp, 16
    ret
.size probe_user, .-probe_user
.bss
.balign 16
.globl probe_user_stack
probe_user_stack:
    .space 4096
.globl probe_user_stack_top
probe_user_stack_top:
