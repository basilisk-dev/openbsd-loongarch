/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "loongarchreg.h"
#ifndef _LOCORE
#define _LOCORE
#endif
#include "frame.h"

/*
 * KSAVE0 is zero in kernel context and the kernel stack top in user context.
 * KSAVE1 holds the CPU's kernel thread pointer. Boot and context-switch code
 * must establish both before entering this path. TLB refill has its own entry.
 * No floating-point/vector registers may be used by the kernel trap dispatcher.
 */
.text
.balign 4096
.globl loongarch_exception
.type loongarch_exception, @function
loongarch_exception:
    csrwr $sp, LA_CSR_KSAVE0
    bnez $sp, 1f
    csrrd $sp, LA_CSR_KSAVE0
1:
    addi.d $sp, $sp, -TF_SIZE
    st.d $r0, $sp, TF_R(0)
    st.d $r1, $sp, TF_R(1)
    st.d $r2, $sp, TF_R(2)
    st.d $r4, $sp, TF_R(4)
    st.d $r5, $sp, TF_R(5)
    st.d $r6, $sp, TF_R(6)
    st.d $r7, $sp, TF_R(7)
    st.d $r8, $sp, TF_R(8)
    st.d $r9, $sp, TF_R(9)
    st.d $r10, $sp, TF_R(10)
    st.d $r11, $sp, TF_R(11)
    st.d $r12, $sp, TF_R(12)
    st.d $r13, $sp, TF_R(13)
    st.d $r14, $sp, TF_R(14)
    st.d $r15, $sp, TF_R(15)
    st.d $r16, $sp, TF_R(16)
    st.d $r17, $sp, TF_R(17)
    st.d $r18, $sp, TF_R(18)
    st.d $r19, $sp, TF_R(19)
    st.d $r20, $sp, TF_R(20)
    st.d $r21, $sp, TF_R(21)
    st.d $r22, $sp, TF_R(22)
    st.d $r23, $sp, TF_R(23)
    st.d $r24, $sp, TF_R(24)
    st.d $r25, $sp, TF_R(25)
    st.d $r26, $sp, TF_R(26)
    st.d $r27, $sp, TF_R(27)
    st.d $r28, $sp, TF_R(28)
    st.d $r29, $sp, TF_R(29)
    st.d $r30, $sp, TF_R(30)
    st.d $r31, $sp, TF_R(31)
    csrrd $t0, LA_CSR_KSAVE0
    st.d $t0, $sp, TF_R(3)
    csrwr $zero, LA_CSR_KSAVE0
    csrrd $tp, LA_CSR_KSAVE1
    csrrd $t0, LA_CSR_ERA
    st.d $t0, $sp, TF_ERA
    csrrd $t0, LA_CSR_PRMD
    st.d $t0, $sp, TF_PRMD
    csrrd $t0, LA_CSR_ESTAT
    st.d $t0, $sp, TF_ESTAT
    csrrd $t0, LA_CSR_BADV
    st.d $t0, $sp, TF_BADV
    move $a0, $sp
    bl loongarch_trap
.size loongarch_exception, .-loongarch_exception

.globl loongarch_exception_return
.type loongarch_exception_return, @function
loongarch_exception_return:
    /* Both trap dispatch and proc_trampoline use this return gate. */
    ld.d $t0, $sp, TF_PRMD
    andi $t0, $t0, LA_PRMD_PPLV
    beqz $t0, 4f
    move $a0, $sp
    bl loongarch_user_return
4:
    /* The dispatcher may have enabled interrupts. Disable before restoring. */
    addi.d $t0, $zero, LA_CRMD_IE
    csrxchg $zero, $t0, LA_CSR_CRMD
    ld.d $t0, $sp, TF_ERA
    csrwr $t0, LA_CSR_ERA
    ld.d $t0, $sp, TF_PRMD
    andi $t1, $t0, LA_PRMD_PPLV
    csrwr $t0, LA_CSR_PRMD
    beqz $t1, 2f
    addi.d $t0, $sp, TF_SIZE
    csrwr $t0, LA_CSR_KSAVE0
    ld.d $tp, $sp, TF_R(2)
    b 3f
2:
    csrwr $zero, LA_CSR_KSAVE0
    /* A blocked kernel trap can resume on another CPU. Its saved tp
     * identifies the old CPU; KSAVE1 identifies the CPU executing now. */
    csrrd $tp, LA_CSR_KSAVE1
3:
    ld.d $r1, $sp, TF_R(1)
    ld.d $r4, $sp, TF_R(4)
    ld.d $r5, $sp, TF_R(5)
    ld.d $r6, $sp, TF_R(6)
    ld.d $r7, $sp, TF_R(7)
    ld.d $r8, $sp, TF_R(8)
    ld.d $r9, $sp, TF_R(9)
    ld.d $r10, $sp, TF_R(10)
    ld.d $r11, $sp, TF_R(11)
    ld.d $r12, $sp, TF_R(12)
    ld.d $r13, $sp, TF_R(13)
    ld.d $r14, $sp, TF_R(14)
    ld.d $r15, $sp, TF_R(15)
    ld.d $r16, $sp, TF_R(16)
    ld.d $r17, $sp, TF_R(17)
    ld.d $r18, $sp, TF_R(18)
    ld.d $r19, $sp, TF_R(19)
    ld.d $r20, $sp, TF_R(20)
    ld.d $r21, $sp, TF_R(21)
    ld.d $r22, $sp, TF_R(22)
    ld.d $r23, $sp, TF_R(23)
    ld.d $r24, $sp, TF_R(24)
    ld.d $r25, $sp, TF_R(25)
    ld.d $r26, $sp, TF_R(26)
    ld.d $r27, $sp, TF_R(27)
    ld.d $r28, $sp, TF_R(28)
    ld.d $r29, $sp, TF_R(29)
    ld.d $r30, $sp, TF_R(30)
    ld.d $r31, $sp, TF_R(31)
    ld.d $sp, $sp, TF_R(3)
    ertn
.size loongarch_exception_return, .-loongarch_exception_return
