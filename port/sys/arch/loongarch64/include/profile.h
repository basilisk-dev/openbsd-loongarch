/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_PROFILE_H_
#define _MACHINE_PROFILE_H_
#ifdef _KERNEL
/* Kernel C never uses floating-point/vector registers. The profiling entry
 * must also avoid them: user state may be live while handling a trap.
 * Clang supplies the caller PC in a0; ra identifies the instrumented function.
 */
#define _MCOUNT_DECL static void __loongarch_mcount
/* Mask only CRMD.IE (bit 2 in CSR 0); preserve its incoming state. */
#define MCOUNT_ENTER do { \
    unsigned long state = 0; \
    __asm__ volatile("csrxchg %0, %1, 0" : "+r"(state) : \
        "r"(4UL) : "memory"); \
    s = state & 4; \
} while (0)
#define MCOUNT_EXIT do { \
    unsigned long state = s; \
    __asm__ volatile("csrxchg %0, %1, 0" : "+r"(state) : \
        "r"(4UL) : "memory"); \
} while (0)
#define MCOUNT __asm__( \
    ".text\n" \
    ".p2align 2\n" \
    ".globl _mcount\n" \
    ".type _mcount,@function\n" \
    "_mcount:\n" \
    "addi.d $sp, $sp, -80\n" \
    "st.d $a0, $sp, 0\n" \
    "st.d $a1, $sp, 8\n" \
    "st.d $a2, $sp, 16\n" \
    "st.d $a3, $sp, 24\n" \
    "st.d $a4, $sp, 32\n" \
    "st.d $a5, $sp, 40\n" \
    "st.d $a6, $sp, 48\n" \
    "st.d $a7, $sp, 56\n" \
    "st.d $ra, $sp, 64\n" \
    "move $a1, $ra\n" \
    "bl __loongarch_mcount\n" \
    "ld.d $a0, $sp, 0\n" \
    "ld.d $a1, $sp, 8\n" \
    "ld.d $a2, $sp, 16\n" \
    "ld.d $a3, $sp, 24\n" \
    "ld.d $a4, $sp, 32\n" \
    "ld.d $a5, $sp, 40\n" \
    "ld.d $a6, $sp, 48\n" \
    "ld.d $a7, $sp, 56\n" \
    "ld.d $ra, $sp, 64\n" \
    "addi.d $sp, $sp, 80\n" \
    "jr $ra\n" \
    ".size _mcount, .-_mcount\n" \
    );
#else
/* Clang passes the caller PC in a0 using the normal function-call ABI.
 * The return address of this call identifies the instrumented function.
 */
#define _MCOUNT_DECL static void __loongarch_mcount
/* Assembly ENTRY instrumentation may run before any argument is saved.
 * Preserve all integer and scalar/vector argument registers and FCSR.
 * CPUCFG selects only instructions supported by the running CPU. */
#define MCOUNT __asm__( \
    ".text\n" \
    ".p2align 2\n" \
    ".globl _mcount\n" \
    ".type _mcount,@function\n" \
    "_mcount:\n" \
    "addi.d $sp, $sp, -336\n" \
    "st.d $a0, $sp, 0\n" \
    "st.d $a1, $sp, 8\n" \
    "st.d $a2, $sp, 16\n" \
    "st.d $a3, $sp, 24\n" \
    "st.d $a4, $sp, 32\n" \
    "st.d $a5, $sp, 40\n" \
    "st.d $a6, $sp, 48\n" \
    "st.d $a7, $sp, 56\n" \
    "st.d $ra, $sp, 64\n" \
    "movfcsr2gr $t0, $fcsr0\n" \
    "st.w $t0, $sp, 72\n" \
    "li.w $t0, 2\n" \
    "cpucfg $t0, $t0\n" \
    "st.w $t0, $sp, 76\n" \
    "andi $t1, $t0, 0x80\n" \
    "beqz $t1, .Lmcount_save_lsx\n" \
    "xvst $xr0, $sp, 80\n" \
    "xvst $xr1, $sp, 112\n" \
    "xvst $xr2, $sp, 144\n" \
    "xvst $xr3, $sp, 176\n" \
    "xvst $xr4, $sp, 208\n" \
    "xvst $xr5, $sp, 240\n" \
    "xvst $xr6, $sp, 272\n" \
    "xvst $xr7, $sp, 304\n" \
    "b .Lmcount_call\n" \
    ".Lmcount_save_lsx:\n" \
    "andi $t1, $t0, 0x40\n" \
    "beqz $t1, .Lmcount_save_scalar\n" \
    "vst $vr0, $sp, 80\n" \
    "vst $vr1, $sp, 112\n" \
    "vst $vr2, $sp, 144\n" \
    "vst $vr3, $sp, 176\n" \
    "vst $vr4, $sp, 208\n" \
    "vst $vr5, $sp, 240\n" \
    "vst $vr6, $sp, 272\n" \
    "vst $vr7, $sp, 304\n" \
    "b .Lmcount_call\n" \
    ".Lmcount_save_scalar:\n" \
    "fst.d $fa0, $sp, 80\n" \
    "fst.d $fa1, $sp, 112\n" \
    "fst.d $fa2, $sp, 144\n" \
    "fst.d $fa3, $sp, 176\n" \
    "fst.d $fa4, $sp, 208\n" \
    "fst.d $fa5, $sp, 240\n" \
    "fst.d $fa6, $sp, 272\n" \
    "fst.d $fa7, $sp, 304\n" \
    ".Lmcount_call:\n" \
    "move $a1, $ra\n" \
    "bl __loongarch_mcount\n" \
    "ld.w $t0, $sp, 76\n" \
    "andi $t1, $t0, 0x80\n" \
    "beqz $t1, .Lmcount_load_lsx\n" \
    "xvld $xr0, $sp, 80\n" \
    "xvld $xr1, $sp, 112\n" \
    "xvld $xr2, $sp, 144\n" \
    "xvld $xr3, $sp, 176\n" \
    "xvld $xr4, $sp, 208\n" \
    "xvld $xr5, $sp, 240\n" \
    "xvld $xr6, $sp, 272\n" \
    "xvld $xr7, $sp, 304\n" \
    "b .Lmcount_done\n" \
    ".Lmcount_load_lsx:\n" \
    "andi $t1, $t0, 0x40\n" \
    "beqz $t1, .Lmcount_load_scalar\n" \
    "vld $vr0, $sp, 80\n" \
    "vld $vr1, $sp, 112\n" \
    "vld $vr2, $sp, 144\n" \
    "vld $vr3, $sp, 176\n" \
    "vld $vr4, $sp, 208\n" \
    "vld $vr5, $sp, 240\n" \
    "vld $vr6, $sp, 272\n" \
    "vld $vr7, $sp, 304\n" \
    "b .Lmcount_done\n" \
    ".Lmcount_load_scalar:\n" \
    "fld.d $fa0, $sp, 80\n" \
    "fld.d $fa1, $sp, 112\n" \
    "fld.d $fa2, $sp, 144\n" \
    "fld.d $fa3, $sp, 176\n" \
    "fld.d $fa4, $sp, 208\n" \
    "fld.d $fa5, $sp, 240\n" \
    "fld.d $fa6, $sp, 272\n" \
    "fld.d $fa7, $sp, 304\n" \
    ".Lmcount_done:\n" \
    "ld.w $t0, $sp, 72\n" \
    "movgr2fcsr $fcsr0, $t0\n" \
    "ld.d $a0, $sp, 0\n" \
    "ld.d $a1, $sp, 8\n" \
    "ld.d $a2, $sp, 16\n" \
    "ld.d $a3, $sp, 24\n" \
    "ld.d $a4, $sp, 32\n" \
    "ld.d $a5, $sp, 40\n" \
    "ld.d $a6, $sp, 48\n" \
    "ld.d $a7, $sp, 56\n" \
    "ld.d $ra, $sp, 64\n" \
    "addi.d $sp, $sp, 336\n" \
    "jr $ra\n" \
    ".size _mcount, .-_mcount\n" \
    );
#endif
#endif
