/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "loongarchreg.h"
#include "secondary.h"
.text
.balign 4
.globl loongarch_secondary_entry
.type loongarch_secondary_entry, @function
loongarch_secondary_entry:
    /* QEMU ROM enters in direct mode with interrupts disabled. No stack. */
    csrwr $zero, LA_CSR_ECFG
    csrwr $zero, LA_CSR_TCFG
    ori $t0, $zero, LA_TICLR_CLR
    csrwr $t0, LA_CSR_TICLR
    /* EDK2 can consume/clear mailbox arguments before entering the kernel.
     * The stable table is reachable physically via this PC-relative address.
     */
    csrrd $t1, LA_CSR_CPUID
    andi $t1, $t1, 0x3ff
    slli.d $t1, $t1, 3
    la.pcrel $t0, loongarch_secondary_records
    dbar 0
    ldx.d $t0, $t0, $t1
    ld.d $t1, $t0, SECONDARY_PGDH
    csrwr $t1, LA_CSR_PGDH
    ld.d $t1, $t0, SECONDARY_REFILL
    csrwr $t1, LA_CSR_TLBRENTRY
    ld.d $t1, $t0, SECONDARY_EXCEPTION
    csrwr $t1, LA_CSR_EENTRY
    ld.d $sp, $t0, SECONDARY_STACK
    ld.d $tp, $t0, SECONDARY_CPU
    ld.d $t8, $t0, SECONDARY_ENTRY
    csrwr $zero, LA_CSR_PGDL
    csrwr $zero, LA_CSR_ASID
    csrwr $zero, LA_CSR_EUEN
    csrwr $zero, LA_CSR_KSAVE0
    move $t0, $tp
    csrwr $t0, LA_CSR_KSAVE1
    ori $t0, $zero, 12
    csrwr $t0, LA_CSR_STLBPS
    ori $t0, $zero, 0x11
    csrwr $t0, LA_CSR_DMW0
    li.d $t0, 0x9000000000000011
    csrwr $t0, LA_CSR_DMW1
    li.d $t0, 0x8000000000000001
    csrwr $t0, LA_CSR_DMW2
    csrwr $zero, LA_CSR_DMW3
    dbar 0
    invtlb 0, $zero, $zero
    ori $t0, $zero, LA_CRMD_PG
    ori $t1, $zero, LA_CRMD_PG | LA_CRMD_DA | LA_CRMD_IE
    csrxchg $t0, $t1, LA_CSR_CRMD
    ibar 0
    /* Execute the final transition through the cached direct map so the
     * temporary identity window can be removed before entering C.
     */
    la.pcrel $t0, .Lsecondary_mapped
    li.d $t1, 0x9000000000000000
    or $t0, $t0, $t1
    jirl $zero, $t0, 0
.Lsecondary_mapped:
    csrwr $zero, LA_CSR_DMW0
    ibar 0
    move $a0, $tp
    jirl $ra, $t8, 0
1:
    idle 0
    b 1b
.size loongarch_secondary_entry, .-loongarch_secondary_entry
