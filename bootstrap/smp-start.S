/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Separate physical entry for CPUs released from QEMU's mailbox wait loop. */
.text
.globl probe_secondary_entry
probe_secondary_entry:
    csrrd $a0, 0x20
    andi $a0, $a0, 0x3ff
    la.pcrel $sp, secondary_stacks
    slli.d $t0, $a0, 14
    add.d $sp, $sp, $t0
    bl probe_secondary
1:
    idle 0
    b 1b
.bss
.balign 16
secondary_stacks: .space 3 * 16384
