/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
.text
.globl proc_trampoline
.type proc_trampoline, @function
proc_trampoline:
    /* sp points at the new trapframe after switchframe restoration. */
    bl proc_trampoline_mi
    move $a0, $s1
    jirl $ra, $s0, 0
    b loongarch_exception_return
.size proc_trampoline, .-proc_trampoline
