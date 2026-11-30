/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
.section .text.entry,"ax",@progbits
.globl _start
_start:
    bl main
    bl _exit
1:  b 1b
.section .note.openbsd.ident,"a",@note
.balign 4
.long 8, 4, 1
.asciz "OpenBSD"
.long 0
