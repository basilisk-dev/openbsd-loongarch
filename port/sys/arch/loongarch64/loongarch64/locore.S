/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "loongarchreg.h"
#include "param.h"

/* QEMU direct ELF loading: physical entry, one CPU, interrupts disabled.
 * PC-relative references initially resolve to physical addresses. Build an
 * initial high mapping before entering C, whose data contains linked pointers.
 * The permanent pmap replaces these temporary RWX mappings immediately.
 */
.section .text.entry,"ax",@progbits
.globl kernel_entry
kernel_entry:
    la.pcrel $t0, __bss_start
    la.pcrel $t1, __bss_end
1:
    bgeu $t0, $t1, 2f
    st.d $zero, $t0, 0
    addi.d $t0, $t0, 8
    b 1b
2:
    la.pcrel $t0, entry_root
    la.pcrel $t1, entry_l2
    li.w $t2, 2048 /* Root index 256 for VM_MIN_KERNEL_ADDRESS. */
    add.d $t2, $t0, $t2
    st.d $t1, $t2, 0
    la.pcrel $t2, entry_l1
    st.d $t2, $t1, 0
    la.pcrel $t3, entry_leaves
    ori $t4, $zero, 16 /* Sixteen leaf tables cover 32 MiB. */
3:
    st.d $t3, $t2, 0
    addi.d $t2, $t2, 8
    li.w $t5, 4096
    add.d $t3, $t3, $t5
    addi.d $t4, $t4, -1
    bnez $t4, 3b
    la.pcrel $t2, entry_leaves
    ori $t3, $zero, 0x53 /* Valid, dirty, global, cached, PLV0. */
    li.w $t4, 8192
4:
    st.d $t3, $t2, 0
    add.d $t3, $t3, $t5
    addi.d $t2, $t2, 8
    addi.d $t4, $t4, -1
    bnez $t4, 4b
    csrwr $t0, LA_CSR_PGDH
    csrwr $zero, LA_CSR_PGDL
    csrwr $zero, LA_CSR_ASID
    ori $t0, $zero, 12
    csrwr $t0, LA_CSR_STLBPS
    la.pcrel $t0, loongarch_tlb_refill
    csrwr $t0, LA_CSR_TLBRENTRY
    ori $t0, $zero, 0x11
    csrwr $t0, LA_CSR_DMW0
    li.d $t0, 0x9000000000000011
    csrwr $t0, LA_CSR_DMW1
    csrwr $zero, LA_CSR_EUEN
    dbar 0
    invtlb 0, $zero, $zero
    ori $t0, $zero, LA_CRMD_PG
    ori $t1, $zero, LA_CRMD_PG | LA_CRMD_DA | LA_CRMD_IE
    csrxchg $t0, $t1, LA_CSR_CRMD
    ibar 0
    la.abs $t0, .Lmapped
    jirl $zero, $t0, 0
.Lmapped:
    la.pcrel $sp, proc0_stack_top
    la.pcrel $tp, cpu_info_primary
    csrwr $zero, LA_CSR_KSAVE0
    move $t0, $tp
    csrwr $t0, LA_CSR_KSAVE1
    la.pcrel $t0, loongarch_exception
    csrwr $t0, LA_CSR_EENTRY
    csrwr $zero, LA_CSR_DMW0
    ibar 0
    bl initloongarch
5:
    idle 0
    b 5b

.bss
.balign 4096
entry_root: .space 4096
entry_l2: .space 4096
entry_l1: .space 4096
entry_leaves: .space 16 * 4096
.globl proc0_uarea
proc0_uarea: .space USPACE
proc0_stack_top:
