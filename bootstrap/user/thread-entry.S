/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
.text
.globl thread_test_entry
.type thread_test_entry,@function
thread_test_entry:
    addi.d $sp, $sp, -16
    st.d $ra, $sp, 8
    bl thread_test_body
    ld.d $ra, $sp, 8
    addi.d $sp, $sp, 16
    /* A returned void callback must not become a threxit copyout address. */
    ori $a0, $zero, 1
    jr $ra
.size thread_test_entry, .-thread_test_entry
