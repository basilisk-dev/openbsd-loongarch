/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
.text
.globl profile_call
.type profile_call,@function
profile_call:
    addi.d $sp, $sp, -16
    st.d $ra, $sp, 8
    ori $a0, $zero, 40
    ori $t0, $zero, 2
    movgr2fr.d $fa0, $t0
    ffint.d.l $fa0, $fa0
    bl profile_sample
.globl profile_frompc
profile_frompc:
    ld.d $ra, $sp, 8
    addi.d $sp, $sp, 16
    jr $ra
.size profile_call, .-profile_call
