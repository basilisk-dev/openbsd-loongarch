/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <machine/asm.h>
ENTRY_NP(profile_asm_call)
    addi.d $sp, $sp, -16
    st.d $ra, $sp, 8
    li.w $a0, 37
    li.w $a1, 1
    li.w $a2, 2
    li.w $a3, 3
    li.w $a4, 4
    li.w $a5, 5
    li.w $a6, 6
    li.w $a7, 7
    li.w $t0, 2
    movgr2fr.d $fa0, $t0
    ffint.d.l $fa0, $fa0
    li.w $t0, 3
    movgr2fr.d $fa7, $t0
    ffint.d.l $fa7, $fa7
    bl profile_asm_sample
.globl profile_asm_frompc
profile_asm_frompc:
    ld.d $ra, $sp, 8
    addi.d $sp, $sp, 16
    jr $ra
END(profile_asm_call)
ENTRY(profile_asm_sample)
    li.w $t0, 1
    bne $a1, $t0, 1f
    li.w $t0, 2
    bne $a2, $t0, 1f
    li.w $t0, 3
    bne $a3, $t0, 1f
    li.w $t0, 4
    bne $a4, $t0, 1f
    li.w $t0, 5
    bne $a5, $t0, 1f
    li.w $t0, 6
    bne $a6, $t0, 1f
    li.w $t0, 7
    bne $a7, $t0, 1f
    ftintrz.l.d $ft0, $fa0
    movfr2gr.d $t0, $ft0
    add.d $a0, $a0, $t0
    ftintrz.l.d $ft0, $fa7
    movfr2gr.d $t0, $ft0
    add.d $a0, $a0, $t0
    jr $ra
1:
    li.w $a0, -1
    jr $ra
END(profile_asm_sample)
