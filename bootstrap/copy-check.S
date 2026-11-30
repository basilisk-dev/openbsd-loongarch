/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "loongarchreg.h"
.text
.globl probe_copy
.type probe_copy, @function
probe_copy:
    addi.d $sp, $sp, -32
    st.d $ra, $sp, 0
    st.d $tp, $sp, 8
    csrrd $t0, LA_CSR_KSAVE1
    st.d $t0, $sp, 16
    la.pcrel $tp, probe_copy_cpu
    move $t0, $tp
    csrwr $t0, LA_CSR_KSAVE1
    bl probe_copy_body
    ld.d $t0, $sp, 16
    csrwr $t0, LA_CSR_KSAVE1
    ld.d $tp, $sp, 8
    ld.d $ra, $sp, 0
    addi.d $sp, $sp, 32
    ret
.size probe_copy, .-probe_copy
