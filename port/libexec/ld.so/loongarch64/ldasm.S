/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
    .section .boot.text,"ax",@progbits
    .p2align 2
    .globl _dl_start
    .type _dl_start,@function
_dl_start:
    move $a0, $sp
    move $fp, $sp
    addi.d $sp, $sp, -128
    move $s0, $sp
    move $a1, $s0
    la.pcrel $a2, _DYNAMIC
    bl _dl_boot_bind
    ld.d $t0, $fp, 0
    addi.d $a0, $fp, 8
    slli.d $t0, $t0, 3
    add.d $a1, $a0, $t0
    addi.d $a1, $a1, 8
    ld.d $a2, $s0, 56
    move $a3, $s0
    bl _dl_boot
    move $sp, $fp
    move $fp, $zero
    la.pcrel $a3, _dl_dtors
    move $ra, $zero
    jr $a0
    .size _dl_start, .-_dl_start

    .text
    .p2align 2
    .globl _dl_bind_start
    .hidden _dl_bind_start
    .type _dl_bind_start,@function
_dl_bind_start:
    /* LLD's PLT header supplies object in t0 and slot byte offset in t1.
     * ld.so uses no FP/vector instructions, preserving those arguments. */
    addi.d $sp, $sp, -80
    st.d $ra, $sp, 72
    st.d $a0, $sp, 0
    st.d $a1, $sp, 8
    st.d $a2, $sp, 16
    st.d $a3, $sp, 24
    st.d $a4, $sp, 32
    st.d $a5, $sp, 40
    st.d $a6, $sp, 48
    st.d $a7, $sp, 56
    move $a0, $t0
    srli.d $a1, $t1, 3
    bl _dl_bind
    move $t3, $a0
    ld.d $a0, $sp, 0
    ld.d $a1, $sp, 8
    ld.d $a2, $sp, 16
    ld.d $a3, $sp, 24
    ld.d $a4, $sp, 32
    ld.d $a5, $sp, 40
    ld.d $a6, $sp, 48
    ld.d $a7, $sp, 56
    ld.d $ra, $sp, 72
    addi.d $sp, $sp, 80
    jr $t3
    .size _dl_bind_start, .-_dl_bind_start
