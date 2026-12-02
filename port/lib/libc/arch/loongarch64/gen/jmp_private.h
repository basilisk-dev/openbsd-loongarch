/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* a0 is the buffer. Saving/restoring preserves a1 (the longjmp result). */
.macro SAVE_CONTEXT
    st.d $sp, $a0, 8
    st.d $ra, $a0, 16
    st.d $fp, $a0, 24
    st.d $s0, $a0, 32
    st.d $s1, $a0, 40
    st.d $s2, $a0, 48
    st.d $s3, $a0, 56
    st.d $s4, $a0, 64
    st.d $s5, $a0, 72
    st.d $s6, $a0, 80
    st.d $s7, $a0, 88
    st.d $s8, $a0, 96
#ifndef _STANDALONE
    fst.d $fs0, $a0, 104
    fst.d $fs1, $a0, 112
    fst.d $fs2, $a0, 120
    fst.d $fs3, $a0, 128
    fst.d $fs4, $a0, 136
    fst.d $fs5, $a0, 144
    fst.d $fs6, $a0, 152
    fst.d $fs7, $a0, 160
    movfcsr2gr $t0, $fcsr0
    st.w $t0, $a0, 168
#endif
    move $a0, $zero
    jr $ra
.endm
.macro RESTORE_CONTEXT
    ld.d $sp, $a0, 8
    ld.d $ra, $a0, 16
    ld.d $fp, $a0, 24
    ld.d $s0, $a0, 32
    ld.d $s1, $a0, 40
    ld.d $s2, $a0, 48
    ld.d $s3, $a0, 56
    ld.d $s4, $a0, 64
    ld.d $s5, $a0, 72
    ld.d $s6, $a0, 80
    ld.d $s7, $a0, 88
    ld.d $s8, $a0, 96
#ifndef _STANDALONE
    fld.d $fs0, $a0, 104
    fld.d $fs1, $a0, 112
    fld.d $fs2, $a0, 120
    fld.d $fs3, $a0, 128
    fld.d $fs4, $a0, 136
    fld.d $fs5, $a0, 144
    fld.d $fs6, $a0, 152
    fld.d $fs7, $a0, 160
    ld.wu $t0, $a0, 168
    /* Restore rounding/enables, but retain current exception status. */
    andi $t0, $t0, 0x31f
    movfcsr2gr $t1, $fcsr0
    li.w $t2, 0x31f
    nor $t2, $t2, $zero
    and $t1, $t1, $t2
    or $t0, $t0, $t1
    movgr2fcsr $fcsr0, $t0
#endif
    addi.w $a0, $a1, 0
    bnez $a0, 91f
    ori $a0, $zero, 1
91: jr $ra
.endm
