/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
.text
.globl probe_context
.type probe_context, @function
probe_context:
    addi.d $sp, $sp, -192
    st.d $ra, $sp, 0
    st.d $fp, $sp, 8
    st.d $s0, $sp, 16
    st.d $s1, $sp, 24
    st.d $s2, $sp, 32
    st.d $s3, $sp, 40
    st.d $s4, $sp, 48
    st.d $s5, $sp, 56
    st.d $s6, $sp, 64
    st.d $s7, $sp, 72
    st.d $s8, $sp, 80
    addi.d $fp, $zero, 100
    addi.d $s0, $zero, 101
    addi.d $s1, $zero, 102
    addi.d $s2, $zero, 103
    addi.d $s3, $zero, 104
    addi.d $s4, $zero, 105
    addi.d $s5, $zero, 106
    addi.d $s6, $zero, 107
    addi.d $s7, $zero, 108
    addi.d $s8, $zero, 109
    addi.d $a0, $sp, 96
    bl setjmp
    bnez $a0, 1f
    move $fp, $zero
    move $s0, $zero
    move $s1, $zero
    move $s2, $zero
    move $s3, $zero
    move $s4, $zero
    move $s5, $zero
    move $s6, $zero
    move $s7, $zero
    move $s8, $zero
    addi.d $a0, $sp, 96
    addi.d $sp, $sp, -32
    bl longjmp
    b 2f
1:
    addi.d $t0, $zero, 1
    bne $a0, $t0, 2f
    addi.d $t0, $zero, 100
    bne $fp, $t0, 2f
    addi.d $t0, $zero, 101
    bne $s0, $t0, 2f
    addi.d $t0, $zero, 102
    bne $s1, $t0, 2f
    addi.d $t0, $zero, 103
    bne $s2, $t0, 2f
    addi.d $t0, $zero, 104
    bne $s3, $t0, 2f
    addi.d $t0, $zero, 105
    bne $s4, $t0, 2f
    addi.d $t0, $zero, 106
    bne $s5, $t0, 2f
    addi.d $t0, $zero, 107
    bne $s6, $t0, 2f
    addi.d $t0, $zero, 108
    bne $s7, $t0, 2f
    addi.d $t0, $zero, 109
    bne $s8, $t0, 2f
    addi.d $a0, $zero, 1
    b 3f
2:
    move $a0, $zero
3:
    ld.d $ra, $sp, 0
    ld.d $fp, $sp, 8
    ld.d $s0, $sp, 16
    ld.d $s1, $sp, 24
    ld.d $s2, $sp, 32
    ld.d $s3, $sp, 40
    ld.d $s4, $sp, 48
    ld.d $s5, $sp, 56
    ld.d $s6, $sp, 64
    ld.d $s7, $sp, 72
    ld.d $s8, $sp, 80
    addi.d $sp, $sp, 192
    ret
.size probe_context, .-probe_context
