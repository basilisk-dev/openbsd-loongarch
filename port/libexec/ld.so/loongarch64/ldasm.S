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
