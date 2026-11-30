/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Direct ELF boot probe. This is not an OpenBSD kernel entry point. */
.section .text.entry,"ax",@progbits
.globl _start
_start:
    /* QEMU direct boot enters in direct-address mode, interrupts disabled. */
    la.pcrel $sp, stack_top
    la.pcrel $t0, __bss_start
    la.pcrel $t1, __bss_end
1:
    bgeu $t0, $t1, 2f
    st.d $zero, $t0, 0
    addi.d $t0, $t0, 8
    b 1b
2:
    bl probe_main
3:
    idle 0
    b 3b
.section .bss,"aw",@nobits
.balign 16
    .space 16384
stack_top:
