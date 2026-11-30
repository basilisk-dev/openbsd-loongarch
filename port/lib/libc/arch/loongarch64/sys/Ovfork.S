/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "SYS.h"
SYSENTRY_HIDDEN(vfork)
    /* The parent and child share a stack until child exec/exit. */
    move $a2, $ra
    SYSTRAP(vfork)
    HANDLE_ERROR()
    move $ra, $a2
    jr $ra
SYSCALL_END_HIDDEN(vfork)
