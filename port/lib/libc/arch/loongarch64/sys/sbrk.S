/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "SYS.h"
#include <sys/errno.h>
.data
.p2align 3
.globl __curbrk
.hidden __curbrk
.type __curbrk,@object
__curbrk: .quad _end
.size __curbrk, 8
.text
ENTRY_NB(sbrk)
    la.pcrel $t1, __curbrk
    ld.d $a2, $t1, 0
    add.d $a3, $a2, $a0
    blt $a0, $zero, 1f
    bltu $a3, $a2, 3f
    b 2f
1:  bltu $a2, $a3, 3f
2:  move $a0, $a3
    SYSTRAP(break)
    HANDLE_ERROR_TARGET(4f)
    st.d $a3, $t1, 0
    move $a0, $a2
    jr $ra
3:  ori $t0, $zero, ENOMEM
    st.w $t0, $tp, TP_OFFSET_ERRNO
    li.d $a0, -1
4:  jr $ra
END(sbrk)
.weak sbrk
