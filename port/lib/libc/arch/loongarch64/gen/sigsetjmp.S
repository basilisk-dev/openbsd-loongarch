/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "SYS.h"
#include <machine/setjmp.h>
#include "jmp_private.h"
ENTRY(sigsetjmp)
    st.w $a1, $a0, 0
    beqz $a1, 1f
    move $a2, $a0
    ori $a0, $zero, 1 /* SIG_BLOCK */
    move $a1, $zero
    SYSTRAP(sigprocmask)
    st.w $a0, $a2, (_JB_SIGMASK * 8)
    move $a0, $a2
1:  SAVE_CONTEXT
END_STRONG(sigsetjmp)
ENTRY(siglongjmp)
    ld.w $t0, $a0, 0
    beqz $t0, 1f
    move $a2, $a0
    move $a3, $a1
    ld.wu $a1, $a2, (_JB_SIGMASK * 8)
    ori $a0, $zero, 3 /* SIG_SETMASK */
    SYSTRAP(sigprocmask)
    move $a0, $a2
    move $a1, $a3
1:  RESTORE_CONTEXT
END_STRONG(siglongjmp)
