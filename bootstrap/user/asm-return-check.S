/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "asm.h"
ENTRY_NP(checked_sum)
    RETGUARD_SETUP(checked_sum, $t8)
    add.d $a0, $a0, $a1
    add.d $a0, $a0, $a2
    add.d $a0, $a0, $a3
    add.d $a0, $a0, $a4
    add.d $a0, $a0, $a5
    add.d $a0, $a0, $a6
    add.d $a0, $a0, $a7
    RETGUARD_CHECK(checked_sum, $t8)
    jr $ra
END(checked_sum)

ENTRY_NP(checked_call)
    RETGUARD_SETUP(checked_call, $t8)
    addi.d $sp, $sp, -16
    st.d $ra, $sp, 0
    RETGUARD_PUSH($t8)
    bl return_check_helper
    li.d $t8, 0xdeadbeef
    RETGUARD_POP($t8)
    ld.d $ra, $sp, 0
    addi.d $sp, $sp, 16
    RETGUARD_CHECK(checked_call, $t8)
    jr $ra
END(checked_call)

ENTRY_NP(checked_bad_cookie)
    RETGUARD_SETUP(checked_bad_cookie, $t8)
    xori $t8, $t8, 1
    RETGUARD_CHECK(checked_bad_cookie, $t8)
    jr $ra
END(checked_bad_cookie)

ENTRY_NP(checked_bad_return)
    RETGUARD_SETUP(checked_bad_return, $t8)
    xori $ra, $ra, 4
    RETGUARD_CHECK(checked_bad_return, $t8)
    jr $ra
END(checked_bad_return)
