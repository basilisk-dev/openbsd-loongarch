/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
.text
.balign 4
.globl db_enter
.type db_enter, @function
db_enter:
    addi.d $sp, $sp, -16
    st.d $ra, $sp, 8
    st.d $fp, $sp, 0
    addi.d $fp, $sp, 16
.globl loongarch_ddb_entry
loongarch_ddb_entry:
    break 1
    ld.d $ra, $sp, 8
    ld.d $fp, $sp, 0
    addi.d $sp, $sp, 16
    ret
.size db_enter, .-db_enter
