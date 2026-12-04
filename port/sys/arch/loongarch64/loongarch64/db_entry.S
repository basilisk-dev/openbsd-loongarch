/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
.text
.balign 4
.globl db_enter
.type db_enter, @function
db_enter:
.globl loongarch_ddb_entry
loongarch_ddb_entry:
    break 1
    ret
.size db_enter, .-db_enter
