/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "loongarchreg.h"
.text
.globl probe_mmu
.type probe_mmu, @function
probe_mmu:
    addi.d $sp, $sp, -32
    st.d $ra, $sp, 0
    st.d $tp, $sp, 8
    csrrd $t0, LA_CSR_KSAVE1
    st.d $t0, $sp, 16
    la.pcrel $tp, probe_mmu_cpu
    move $t0, $tp
    csrwr $t0, LA_CSR_KSAVE1
    bl probe_mmu_body
    ld.d $t0, $sp, 16
    csrwr $t0, LA_CSR_KSAVE1
    ld.d $tp, $sp, 8
    ld.d $ra, $sp, 0
    addi.d $sp, $sp, 32
    ret
.size probe_mmu, .-probe_mmu

.globl probe_mmu_code
probe_mmu_code:
    addi.d $a0, $zero, 42
    ret
.globl probe_mmu_code_end
probe_mmu_code_end:

/* Execute a translated PLV3 load followed by a test syscall. */
.globl probe_mapped_user
.type probe_mapped_user, @function
probe_mapped_user:
    addi.d $sp, $sp, -16
    st.d $ra, $sp, 0
    st.d $tp, $sp, 8
    la.pcrel $t0, probe_mapped_kernel_sp
    st.d $sp, $t0, 0
    move $t0, $sp
    csrwr $t0, LA_CSR_KSAVE0
    csrwr $a0, LA_CSR_ERA
    addi.d $t0, $zero, 3
    csrwr $t0, LA_CSR_PRMD
    move $tp, $zero
    addi.d $sp, $a1, 2047
    addi.d $sp, $sp, 1
    ertn
.globl probe_mapped_return
probe_mapped_return:
    ld.d $tp, $sp, 8
    ld.d $ra, $sp, 0
    addi.d $sp, $sp, 16
    ret
.size probe_mapped_user, .-probe_mapped_user
.globl probe_user_load_code
probe_user_load_code:
    ld.d $a0, $a1, 128
    syscall 0
    b .
.globl probe_user_load_end
probe_user_load_end:

.globl probe_user_value_code
probe_user_value_code:
    addi.d $a0, $zero, 73
    syscall 0
.globl probe_user_value_end
probe_user_value_end:
