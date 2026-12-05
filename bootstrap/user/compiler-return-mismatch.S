/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
.text
.p2align 2
.globl adjust_saved_return
.type adjust_saved_return, @function
adjust_saved_return:
	ld.d $t0, $a0, -8
	bne $t0, $a1, 2f
	beqz $a2, 1f
	xori $t0, $t0, 4
	st.d $t0, $a0, -8
1:
	ori $a0, $zero, 1
	jr $ra
2:
	move $a0, $zero
	jr $ra
.size adjust_saved_return, .-adjust_saved_return
