/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "assym.h"
#include <sys/errno.h>

.text
/* a0=source, a1=destination, a2=length. t0/t1 survive in the trap frame. */
.macro enter_copy recovery
    ld.d $t0, $tp, CI_CURPCB
    ld.d $t1, $t0, PCB_ONFAULT
    la.pcrel $t2, \recovery
    st.d $t2, $t0, PCB_ONFAULT
.endm
.macro leave_copy
    st.d $t1, $t0, PCB_ONFAULT
    ret
.endm
.macro user_range reg
    /* Exclusive user limit, including wraparound-safe whole-range check. */
    li.d $t2, COPY_USER_LIMIT
    bgeu \reg, $t2, .Lbad
    sub.d $t2, $t2, \reg
    bltu $t2, $a2, .Lbad
.endm

.globl copyin
.type copyin, @function
copyin:
    beqz $a2, .Lzero
    user_range $a0
    b .Lcopy
.size copyin, .-copyin
.globl copyout
.type copyout, @function
copyout:
    beqz $a2, .Lzero
    user_range $a1
    b .Lcopy
.size copyout, .-copyout
.globl kcopy
.type kcopy, @function
kcopy:
    beqz $a2, .Lzero
.Lcopy:
    enter_copy .Lfault
1:
    ld.bu $t2, $a0, 0
    st.b $t2, $a1, 0
    addi.d $a0, $a0, 1
    addi.d $a1, $a1, 1
    addi.d $a2, $a2, -1
    bnez $a2, 1b
    move $a0, $zero
    leave_copy
.Lfault:
    addi.d $a0, $zero, EFAULT
    leave_copy
.Lbad:
    addi.d $a0, $zero, EFAULT
    ret
.Lzero:
    move $a0, $zero
    ret
.size kcopy, .-kcopy

.globl copyin32
.type copyin32, @function
copyin32:
    andi $t2, $a0, 3
    bnez $t2, .Lbad
    addi.d $a2, $zero, 4
    user_range $a0
    enter_copy .Lfault
    ld.w $t2, $a0, 0
    st.w $t2, $a1, 0
    move $a0, $zero
    leave_copy
.size copyin32, .-copyin32

/* a3=lencopied. String loops check each user byte, stopping at the NUL. */
.globl copyinstr
.type copyinstr, @function
copyinstr:
    move $a4, $zero
    b .Lstr
.size copyinstr, .-copyinstr
.globl copyoutstr
.type copyoutstr, @function
copyoutstr:
    addi.d $a4, $zero, 1
.Lstr:
    move $a5, $zero
    beqz $a2, .Llong_early
    enter_copy .Lstrfault
    li.d $t3, COPY_USER_LIMIT
1:
    bnez $a4, 2f
    bgeu $a0, $t3, .Lstrfault
    b 3f
2:
    bgeu $a1, $t3, .Lstrfault
3:
    ld.bu $t2, $a0, 0
    st.b $t2, $a1, 0
    addi.d $a0, $a0, 1
    addi.d $a1, $a1, 1
    addi.d $a5, $a5, 1
    addi.d $a2, $a2, -1
    beqz $t2, .Lstrsuccess
    bnez $a2, 1b
    addi.d $a0, $zero, ENAMETOOLONG
    b .Lstrdone
.Lstrsuccess:
    move $a0, $zero
    b .Lstrdone
.Lstrfault:
    addi.d $a0, $zero, EFAULT
.Lstrdone:
    st.d $t1, $t0, PCB_ONFAULT
    b .Llength
.Llong_early:
    addi.d $a0, $zero, ENAMETOOLONG
.Llength:
    beqz $a3, 4f
    st.d $a5, $a3, 0
4:
    ret
.size copyoutstr, .-copyoutstr
