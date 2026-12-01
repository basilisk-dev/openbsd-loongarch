/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "compat.h"
#include <stdint.h>
#include <elf.h>
#include <bsd/unistd.h>
/* crunchgen re-enters option parsing when dispatching to crunchide. */
#define getopt bsd_getopt

/* The host tool handles the target's little-endian ELF64 objects. */
#define MACHINE "loongarch64"
#define Elf_Ehdr Elf64_Ehdr
#define Elf_Phdr Elf64_Phdr
#define Elf_Shdr Elf64_Shdr
#define Elf_Sym Elf64_Sym
#define Elf_Rel Elf64_Rel
#define Elf_RelA Elf64_Rela
#define ELF_R_INFO ELF64_R_INFO
#define ELF_R_SYM ELF64_R_SYM
#define ELF_R_TYPE ELF64_R_TYPE
