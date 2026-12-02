/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#define _DYN_LOADER
#include <sys/types.h>
#include <sys/exec_elf.h>
#include <sys/syscall.h>
#include <sys/unistd.h>
#include <machine/reloc.h>
#include "util.h"
#include "resolve.h"

int64_t pcookie __attribute__((section(".openbsd.randomdata"))) __dso_hidden;
void _dl_bind_start(void);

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
	Elf_Addr *got = (void *)object->Dyn.info[DT_PLTGOT];
	Elf_RelA *rel = (void *)object->Dyn.info[DT_JMPREL];
	size_t count = object->Dyn.info[DT_PLTRELSZ] / sizeof(*rel);

	if (object->Dyn.info[DT_PLTREL] != DT_RELA) return 0;
	if (!lazy) return _dl_md_reloc(object, DT_JMPREL, DT_PLTRELSZ);
	for (size_t i = 0; i < count; i++, rel++) {
		Elf_Addr *where = (void *)(object->obj_base + rel->r_offset);
		if (ELF_R_TYPE(rel->r_info) != R_LARCH_JUMP_SLOT)
			_dl_die("invalid LoongArch PLT relocation");
		*where += object->obj_base;
	}
	if (got != NULL) {
		got[0] = (Elf_Addr)_dl_bind_start;
		got[1] = (Elf_Addr)object;
	}
	return 0;
}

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
	struct {
		struct __kbind param;
		Elf_Addr newval;
	} buf;
	buf.newval = found.obj->obj_base + found.sym->st_value + rel->r_addend;
	if (found.obj->traced && _dl_trace_plt(found.obj,
	    object->dyn.strtab + sym->st_name))
		return buf.newval;
	buf.param.kb_addr = (void *)(object->obj_base + rel->r_offset);
	buf.param.kb_size = sizeof(Elf_Addr);
	/* Inline at one call site: kbind authenticates both PC and cookie. */
	register long number __asm("t0") = SYS_kbind;
	register void *arg1 __asm("a0") = &buf;
	register long arg2 __asm("a1") = sizeof(buf);
	register long arg3 __asm("a2") = pcookie;
	__asm volatile("syscall 0" : "+r" (number), "+r" (arg1)
	    : "r" (arg2), "r" (arg3) : "memory");
	if (number != 0)
		_dl_die("LoongArch lazy binding update failed");
	return buf.newval;
}
