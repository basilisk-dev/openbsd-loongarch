/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Native ABI integration fixture, not the release init or a libc replacement. */
#include <sys/syscall.h>
.macro trap number
    ori $t0, $zero, \number
.Lcall\@:
    syscall 0
    .pushsection .openbsd.syscalls,"",@progbits
    .long .Lcall\@
    .long \number
    .popsection
.endm
.section .text.entry,"ax",@progbits
.globl _start
_start:
    ori $s0, $zero, 10
    trap SYS_getpid
    bnez $t0, failed
    ori $t1, $zero, 1
    bne $a0, $t1, failed
    ori $s0, $zero, 11
    la.pcrel $a0, filename
    move $a1, $zero /* O_RDONLY */
    move $a2, $zero
    trap SYS_open
    bnez $t0, failed
    move $s1, $a0
    ori $s0, $zero, 12
    la.pcrel $a1, buffer
    ori $a2, $zero, 256
    trap SYS_read
    bnez $t0, failed
    la.pcrel $t1, expected_length
    ld.wu $t1, $t1, 0
    bne $a0, $t1, failed
    la.pcrel $t2, buffer
    la.pcrel $t3, expected
1:
    ld.bu $t4, $t2, 0
    ld.bu $t5, $t3, 0
    bne $t4, $t5, failed
    addi.d $t2, $t2, 1
    addi.d $t3, $t3, 1
    addi.d $t1, $t1, -1
    bnez $t1, 1b
    ori $s0, $zero, 13
    move $a0, $s1
    trap SYS_close
    bnez $t0, failed
    ori $s0, $zero, 14
    li.w $a0, 0x1008 /* RB_HALT | RB_POWERDOWN, with normal sync */
    trap SYS_reboot
failed:
    move $a0, $s0
    trap SYS_exit
2:  b 2b
.section .rodata,"a",@progbits
filename: .asciz "/etc/port-status"
expected: .ascii "OpenBSD LoongArch root-mount fixture; no userland is installed.\n"
expected_end:
.balign 4
expected_length: .long expected_end - expected
.section .bss,"aw",@nobits
.balign 16
buffer: .space 256
.section .note.openbsd.ident,"a",@note
.balign 4
.long 8, 4, 1
.asciz "OpenBSD"
.long 0
