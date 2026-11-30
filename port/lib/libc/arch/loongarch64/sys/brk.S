/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "SYS.h"
.data
.p2align 3
.Lminbrk: .quad _end
.text
ENTRY_NB(brk)
    la.pcrel $t1, .Lminbrk
    ld.d $t2, $t1, 0
    bgeu $a0, $t2, 1f
    move $a0, $t2
1:  move $a2, $a0
    la.pcrel $t1, __curbrk
    SYSTRAP(break)
    HANDLE_ERROR_TARGET(2f)
    st.d $a2, $t1, 0
    move $a0, $zero
2:  jr $ra
END(brk)
.weak brk
