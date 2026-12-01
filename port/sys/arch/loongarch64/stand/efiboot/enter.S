/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#define _LOCORE
#include <machine/bootinfo.h>
.text
.globl efi_enter_kernel
efi_enter_kernel:
    /* No firmware calls after this point; the kernel installs its own MMU. */
    move $t0, $a0
    ori $t1, $zero, 4
    csrxchg $zero, $t1, 0x0
    csrwr $zero, 0x4
    csrwr $zero, 0x41
    ori $t1, $zero, 1
    csrwr $t1, 0x44
    li.d $a0, LOONGARCH_BOOTINFO_MAGIC
    dbar 0
    ibar 0
    jirl $zero, $t0, 0
