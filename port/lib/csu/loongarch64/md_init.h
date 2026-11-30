/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _LOONGARCH64_MD_INIT_H_
#define _LOONGARCH64_MD_INIT_H_

/* The entry ABI supplies argc/argv/envp on the stack and cleanup in a3. */
#define MD_CRT0_START \
    __asm__(".text\n.p2align 2\n" \
    ".globl _start\n.globl __start\n" \
    ".type _start,@function\n.type __start,@function\n" \
    "_start:\n__start:\n" \
    "ld.d $a0, $sp, 0\n" \
    "addi.d $a1, $sp, 8\n" \
    "slli.d $t0, $a0, 3\n" \
    "add.d $a2, $a1, $t0\n" \
    "addi.d $a2, $a2, 8\n" \
    "move $fp, $zero\n" \
    "move $ra, $zero\n" \
    "b ___start\n" \
    ".size _start, .-_start\n.size __start, .-__start\n")

/* crtbegin/crtend bracket .init/.fini fragments in link order. */
#define MD_SECTION_PROLOGUE(section, entry) \
    __asm__(".pushsection " section ",\"ax\",@progbits\n" \
    ".p2align 2\n.globl " #entry "\n.type " #entry ",@function\n" \
    #entry ":\n" \
    "addi.d $sp, $sp, -16\n" \
    "st.d $ra, $sp, 8\n" \
    "st.d $fp, $sp, 0\n" \
    "addi.d $fp, $sp, 16\n.popsection\n")

#define MD_SECT_CALL_FUNC(section, func) \
    __asm__(".pushsection " section ",\"ax\",@progbits\n" \
    "bl " #func "\n.popsection\n")

#define MD_SECTION_EPILOGUE(section) \
    __asm__(".pushsection " section ",\"ax\",@progbits\n" \
    "ld.d $ra, $sp, 8\n" \
    "ld.d $fp, $sp, 0\n" \
    "addi.d $sp, $sp, 16\n" \
    "jr $ra\n.popsection\n")

/* Relocate static PIE before entering libc or accessing the TLS/stack guard. */
#define MD_RCRT0_START \
    char **environ, *__progname; \
    __asm__(".text\n.p2align 2\n" \
    ".globl _start\n.globl __start\n" \
    ".type _start,@function\n.type __start,@function\n" \
    "_start:\n__start:\n" \
    "move $a0, $sp\n" \
    "move $fp, $sp\n" \
    "addi.d $sp, $sp, -128\n" \
    "move $a1, $sp\n" \
    "la.pcrel $a2, _DYNAMIC\n" \
    "bl _dl_boot_bind\n" \
    "move $sp, $fp\n" \
    "ld.d $a0, $sp, 0\n" \
    "addi.d $a1, $sp, 8\n" \
    "slli.d $t0, $a0, 3\n" \
    "add.d $a2, $a1, $t0\n" \
    "addi.d $a2, $a2, 8\n" \
    "move $a3, $zero\n" \
    "move $fp, $zero\n" \
    "move $ra, $zero\n" \
    "b ___start\n" \
    ".size _start, .-_start\n.size __start, .-__start\n" \
    "_csu_abort:\nbreak 0\n")
#endif
