/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "SYS.h"
/* a0=params, a1=size, a2=start function, a3=argument */
ENTRY(__tfork_thread)
    SYSTRAP(__tfork)
    HANDLE_ERROR_TARGET(2f)
    beqz $a0, 1f
2:  jr $ra
1:  /* Keep SP inside the stack mapping even after the callback returns. */
    addi.d $sp, $sp, -16
    move $a0, $a3
    jirl $ra, $a2, 0
    /* A void function's a0 is unspecified; __threxit expects a pointer. */
    move $a0, $zero
    SYSTRAP(__threxit)
    break 0
END(__tfork_thread)
