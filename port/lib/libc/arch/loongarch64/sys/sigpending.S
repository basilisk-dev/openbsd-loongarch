/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "SYS.h"
SYSENTRY(sigpending)
    move $a2, $a0
    SYSTRAP(sigpending)
    HANDLE_ERROR_TARGET(1f)
    st.w $a0, $a2, 0
    move $a0, $zero
1:  jr $ra
SYSCALL_END(sigpending)
