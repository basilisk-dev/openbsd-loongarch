/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <machine/setjmp.h>
#if _JBLEN * 8 > 256
#error Test stack reserve is too small
#endif
.text
.globl check_jump_registers
.type check_jump_registers,@function
check_jump_registers:
    addi.d $sp, $sp, -512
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
    fst.d $fs0, $sp, 96
    fst.d $fs1, $sp, 104
    fst.d $fs2, $sp, 112
    fst.d $fs3, $sp, 120
    fst.d $fs4, $sp, 128
    fst.d $fs5, $sp, 136
    fst.d $fs6, $sp, 144
    fst.d $fs7, $sp, 152
    movfcsr2gr $t0, $fcsr0
    st.w $t0, $sp, 160
    la.pcrel $t0, expected_sp
    st.d $sp, $t0, 0
    ori $fp, $zero, 2048
    ori $s0, $zero, 2049
    ori $s1, $zero, 2050
    ori $s2, $zero, 2051
    ori $s3, $zero, 2052
    ori $s4, $zero, 2053
    ori $s5, $zero, 2054
    ori $s6, $zero, 2055
    ori $s7, $zero, 2056
    ori $s8, $zero, 2057
    ori $t0, $zero, 2304
    movgr2fr.d $fs0, $t0
    ori $t0, $zero, 2305
    movgr2fr.d $fs1, $t0
    ori $t0, $zero, 2306
    movgr2fr.d $fs2, $t0
    ori $t0, $zero, 2307
    movgr2fr.d $fs3, $t0
    ori $t0, $zero, 2308
    movgr2fr.d $fs4, $t0
    ori $t0, $zero, 2309
    movgr2fr.d $fs5, $t0
    ori $t0, $zero, 2310
    movgr2fr.d $fs6, $t0
    ori $t0, $zero, 2311
    movgr2fr.d $fs7, $t0
    ori $t0, $zero, 0x100
    movgr2fcsr $fcsr0, $t0
    addi.d $a0, $sp, 256
    bl _setjmp
    bnez $a0, returned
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
    movgr2fr.d $fs0, $zero
    movgr2fr.d $fs1, $zero
    movgr2fr.d $fs2, $zero
    movgr2fr.d $fs3, $zero
    movgr2fr.d $fs4, $zero
    movgr2fr.d $fs5, $zero
    movgr2fr.d $fs6, $zero
    movgr2fr.d $fs7, $zero
    movgr2fcsr $fcsr0, $zero
    addi.d $a0, $sp, 256
    move $a1, $zero
    addi.d $sp, $sp, 32
    bl _longjmp
returned:
    la.pcrel $t0, expected_sp
    ld.d $t0, $t0, 0
    bne $sp, $t0, bad_stack
    ori $t0, $zero, 1
    bne $a0, $t0, failed
    ori $t0, $zero, 2048
    bne $fp, $t0, failed
    ori $t0, $zero, 2049
    bne $s0, $t0, failed
    ori $t0, $zero, 2050
    bne $s1, $t0, failed
    ori $t0, $zero, 2051
    bne $s2, $t0, failed
    ori $t0, $zero, 2052
    bne $s3, $t0, failed
    ori $t0, $zero, 2053
    bne $s4, $t0, failed
    ori $t0, $zero, 2054
    bne $s5, $t0, failed
    ori $t0, $zero, 2055
    bne $s6, $t0, failed
    ori $t0, $zero, 2056
    bne $s7, $t0, failed
    ori $t0, $zero, 2057
    bne $s8, $t0, failed
    movfr2gr.d $t1, $fs0
    ori $t0, $zero, 2304
    bne $t1, $t0, failed
    movfr2gr.d $t1, $fs1
    ori $t0, $zero, 2305
    bne $t1, $t0, failed
    movfr2gr.d $t1, $fs2
    ori $t0, $zero, 2306
    bne $t1, $t0, failed
    movfr2gr.d $t1, $fs3
    ori $t0, $zero, 2307
    bne $t1, $t0, failed
    movfr2gr.d $t1, $fs4
    ori $t0, $zero, 2308
    bne $t1, $t0, failed
    movfr2gr.d $t1, $fs5
    ori $t0, $zero, 2309
    bne $t1, $t0, failed
    movfr2gr.d $t1, $fs6
    ori $t0, $zero, 2310
    bne $t1, $t0, failed
    movfr2gr.d $t1, $fs7
    ori $t0, $zero, 2311
    bne $t1, $t0, failed
    movfcsr2gr $t1, $fcsr0
    ori $t0, $zero, 0x100
    bne $t1, $t0, failed
    move $a0, $zero
    b done
bad_stack:
    move $sp, $t0
failed:
    ori $a0, $zero, 76
done:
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
    fld.d $fs0, $sp, 96
    fld.d $fs1, $sp, 104
    fld.d $fs2, $sp, 112
    fld.d $fs3, $sp, 120
    fld.d $fs4, $sp, 128
    fld.d $fs5, $sp, 136
    fld.d $fs6, $sp, 144
    fld.d $fs7, $sp, 152
    ld.wu $t0, $sp, 160
    movgr2fcsr $fcsr0, $t0
    addi.d $sp, $sp, 512
    jr $ra
.size check_jump_registers, .-check_jump_registers
.bss
.p2align 3
expected_sp: .space 8
