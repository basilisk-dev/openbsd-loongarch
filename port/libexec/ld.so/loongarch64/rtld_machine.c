/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#define _DYN_LOADER
#include <sys/types.h>
#include <sys/exec_elf.h>
#include <machine/reloc.h>
#include "util.h"
#include "resolve.h"

int
_dl_md_reloc(elf_object_t *object, int tag, int size_tag)
{
	Elf_RelA *rel = (void *)object->Dyn.info[tag];
	size_t count = object->Dyn.info[size_tag] / sizeof(*rel);
	int failures = 0;
	if (rel == NULL) return 0;
	for (size_t i = 0; i < count; i++, rel++) {
		Elf_Word type = ELF_R_TYPE(rel->r_info);
		Elf_Word index = ELF_R_SYM(rel->r_info);
		Elf_Addr *where = (void *)(object->obj_base + rel->r_offset);
		Elf_Addr value = rel->r_addend;
		const Elf_Sym *sym = NULL;
		const elf_object_t *owner = object;
		if (type == R_LARCH_NONE) continue;
		if (type == R_LARCH_RELATIVE) {
			*where = object->obj_base + rel->r_addend;
			continue;
		}
		if (type != R_LARCH_64 && type != R_LARCH_32 &&
		    type != R_LARCH_JUMP_SLOT && type != R_LARCH_COPY &&
		    type != R_LARCH_TLS_TPREL64)
			_dl_die("unsupported LoongArch relocation %u", type);
		if (index) {
			sym = object->dyn.symtab + index;
			if (ELF_ST_BIND(sym->st_info) != STB_LOCAL || type == R_LARCH_COPY) {
				struct sym_res found = _dl_find_symbol(object->dyn.strtab + sym->st_name,
				    (type == R_LARCH_COPY ? SYM_SEARCH_OTHER : SYM_SEARCH_ALL) |
				    SYM_WARNNOTFOUND | (type == R_LARCH_JUMP_SLOT ? SYM_PLT : SYM_NOTPLT),
				    sym, object);
				if (found.sym == NULL) {
					if (ELF_ST_BIND(sym->st_info) != STB_WEAK) failures++;
					sym = NULL;
					owner = NULL;
				} else {
					if (type == R_LARCH_COPY) {
						_dl_bcopy((void *)(found.obj->obj_base + found.sym->st_value),
						    where, sym->st_size);
						continue;
					}
					sym = found.sym;
					owner = found.obj;
				}
			}
		}
		if (type == R_LARCH_TLS_TPREL64)
			value += (owner ? owner->tls_offset : 0) + (sym ? sym->st_value : 0);
		else if (sym)
			value += owner->obj_base + sym->st_value;
		if (type == R_LARCH_32) *(Elf32_Word *)where = value;
		else *where = value;
	}
	return failures;
}

int
_dl_md_reloc_got(elf_object_t *object, int lazy)
{
	/* Eager resolution is valid for lazy requests too; no resolver trampoline yet. */
	(void)lazy;
	if (object->Dyn.info[DT_PLTREL] != DT_RELA) return 0;
	return _dl_md_reloc(object, DT_JMPREL, DT_PLTRELSZ);
}

/* Resolver entry retained for debugger visibility. Eager PLT setup above
 * means no runtime trampoline calls it in the current implementation. */
Elf_Addr
_dl_bind(elf_object_t *object, int index)
{
	Elf_RelA *rel = (void *)object->Dyn.info[DT_JMPREL];
	const Elf_Sym *sym;
	struct sym_res found;
	if (index < 0 || (size_t)index >= object->Dyn.info[DT_PLTRELSZ] / sizeof(*rel))
		_dl_die("invalid LoongArch PLT index %d", index);
	rel += index;
	sym = object->dyn.symtab + ELF_R_SYM(rel->r_info);
	found = _dl_find_symbol(object->dyn.strtab + sym->st_name,
	    SYM_SEARCH_ALL | SYM_WARNNOTFOUND | SYM_PLT, sym, object);
	if (found.sym == NULL) _dl_die("unresolved LoongArch PLT symbol");
	return found.obj->obj_base + found.sym->st_value + rel->r_addend;
}
