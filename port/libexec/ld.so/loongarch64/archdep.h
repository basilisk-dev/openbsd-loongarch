/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _LOONGARCH64_ARCHDEP_H_
#define _LOONGARCH64_ARCHDEP_H_
#define RELOC_TAG DT_RELA
#define MACHID 258
/* Used by the release self-relocating static startup in lib/csu/boot.h. */
#ifdef RCRT0
static inline void
RELOC_DYN(const Elf_RelA *r, const Elf_Sym *s, Elf_Addr *p, unsigned long base)
{
    if (ELF_R_TYPE(r->r_info) == R_LARCH_RELATIVE)
        *p = base + r->r_addend;
    else if (ELF_R_TYPE(r->r_info) == R_LARCH_64)
        *p = base + s->st_value + r->r_addend;
    else
        _csu_abort();
}
#endif
#endif
