/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "SYS.h"
SYSENTRY_HIDDEN(sigprocmask)
    beqz $a1, 1f
    ld.wu $a1, $a1, 0
    b 2f
1:  ori $a0, $zero, 1 /* SIG_BLOCK with an empty set queries the mask. */
    move $a1, $zero
2:  SYSTRAP(sigprocmask)
    HANDLE_ERROR_TARGET(3f)
    beqz $a2, 1f
    st.w $a0, $a2, 0
1:  move $a0, $zero
3:  jr $ra
SYSCALL_END_HIDDEN(sigprocmask)
