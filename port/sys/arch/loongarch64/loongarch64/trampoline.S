/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "loongarchreg.h"
.text
.globl proc_trampoline
.type proc_trampoline, @function
proc_trampoline:
    /* sp points at the new trapframe after switchframe restoration. */
    /* A new process has no suspended cpu_switchto continuation to restore
     * CRMD. Keep the scheduler IPL mask, but admit IPIs before MI can wait
     * for the kernel lock held by a CPU performing a TLB shootdown.
     */
    ori $t0, $zero, LA_CRMD_IE
    csrxchg $t0, $t0, LA_CSR_CRMD
    bl proc_trampoline_mi
    move $a0, $s1
    jirl $ra, $s0, 0
    b loongarch_exception_return
.size proc_trampoline, .-proc_trampoline
