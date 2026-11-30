/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "loongarchreg.h"

/*
 * TLBRENTRY must contain this entry's physical address. Hardware enters direct
 * addressing mode with interrupts disabled. Never touch the normal stack or
 * KSAVE0/1: a refill may interrupt exception entry itself. KSAVE2/3 are reserved
 * for this path. The supported CPU must provide at least four SAVE registers.
 *
 * Four levels of 512 64-bit entries, with raw physical directory pointers.
 * Missing directories install an invalid pair so the retry takes the normal
 * page-invalid exception and reaches VM fault handling instead of refilling
 * forever. Huge pages are not supported by this walker.
 */
.text
.balign 4096
.globl loongarch_tlb_refill
.type loongarch_tlb_refill, @function
loongarch_tlb_refill:
    csrwr $t0, LA_CSR_TLBRSAVE
    csrwr $t1, LA_CSR_KSAVE2
    csrwr $t2, LA_CSR_KSAVE3
    csrrd $t0, LA_CSR_PGD
    csrrd $t1, LA_CSR_TLBRBADV
.macro walk shift
    beqz $t0, .Lmissing
    srli.d $t2, $t1, \shift
    andi $t2, $t2, 511
    slli.d $t2, $t2, 3
    add.d $t0, $t0, $t2
    ld.d $t0, $t0, 0
.endm
    walk 39
    walk 30
    walk 21
    beqz $t0, .Lmissing
    srli.d $t2, $t1, 12
    andi $t2, $t2, 510
    slli.d $t2, $t2, 3
    add.d $t0, $t0, $t2
    ld.d $t1, $t0, 0
    bstrins.d $t1, $zero, 11, 7 /* remove software-only leaf bits */
    bstrins.d $t1, $zero, 60, 60 /* remove software managed flag */
    csrwr $t1, LA_CSR_TLBRELO0
    ld.d $t1, $t0, 8
    bstrins.d $t1, $zero, 11, 7 /* remove software-only leaf bits */
    bstrins.d $t1, $zero, 60, 60 /* remove software managed flag */
    csrwr $t1, LA_CSR_TLBRELO1
    b .Lfill
.Lmissing:
    csrwr $zero, LA_CSR_TLBRELO0
    csrwr $zero, LA_CSR_TLBRELO1
.Lfill:
    csrrd $t1, LA_CSR_TLBRBADV
    srli.d $t1, $t1, 13
    slli.d $t1, $t1, 13
    ori $t1, $t1, 12
    csrwr $t1, LA_CSR_TLBREHI
    tlbfill
    csrrd $t2, LA_CSR_KSAVE3
    csrrd $t1, LA_CSR_KSAVE2
    csrrd $t0, LA_CSR_TLBRSAVE
    ertn
.size loongarch_tlb_refill, .-loongarch_tlb_refill
