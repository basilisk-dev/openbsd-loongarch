/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "SYS.h"
SYSENTRY_HIDDEN(sigsuspend)
    ld.wu $a0, $a0, 0
    SYSTRAP(sigsuspend)
    HANDLE_ERROR_TARGET(1f)
    move $a0, $zero
1:  jr $ra
SYSCALL_END_HIDDEN(sigsuspend)
