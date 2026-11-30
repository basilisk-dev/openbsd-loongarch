/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/param.h>
#include <sys/kcore.h>
#include <db.h>
#include <kvm.h>
#include <limits.h>
#include <stdlib.h>
#include <stdint.h>
#include <unistd.h>
#include <machine/kcore.h>
#include <machine/pte.h>
#include <machine/vmparam.h>
#include "kvm_private.h"

void
_kvm_freevtop(kvm_t *kd)
{
	free(kd->vmst);
	kd->vmst = NULL;
}

int
_kvm_initvtop(kvm_t *kd)
{
	cpu_kcore_hdr_t *h = kd->cpu_data;
	uint64_t end = 0, size = 0;
	unsigned int i;
	if (ISALIVE(kd))
		return 0;
	if (kd->cpu_dsize < sizeof(*h) || h == NULL ||
	    h->version != LOONGARCH_KCORE_VERSION || h->page_shift != PAGE_SHIFT ||
	    h->nram_segs == 0 || h->nram_segs > NPHYS_RAM_SEGS ||
	    h->pgdir_pa == 0 || (h->pgdir_pa & ~LA_PTE_PA_MASK) || kd->dump_off < 0)
		goto bad;
	for (i = 0; i < h->nram_segs; i++) {
		phys_ram_seg_t *r = &h->ram_segs[i];
		if (r->size == 0 || ((r->start | r->size) & PAGE_MASK) ||
		    r->start < end || r->start >= (1ULL << 48) ||
		    r->size > (1ULL << 48) - r->start)
			goto bad;
		end = r->start + r->size;
		size += r->size;
	}
	if (size > INT64_MAX - (uint64_t)kd->dump_off ||
	    _kvm_pa2off(kd, h->pgdir_pa) == -1)
		goto bad;
	return 0;
bad:
	_kvm_err(kd, 0, "invalid LoongArch dump header");
	return -1;
}

off_t
_kvm_pa2off(kvm_t *kd, paddr_t pa)
{
	cpu_kcore_hdr_t *h = kd->cpu_data;
	off_t offset = kd->dump_off;
	unsigned int i;
	for (i = 0; i < h->nram_segs; i++) {
		phys_ram_seg_t *r = &h->ram_segs[i];
		if (pa >= r->start && pa - r->start < r->size)
			return offset + (pa - r->start);
		offset += r->size;
	}
	_kvm_err(kd, 0, "physical address %lx not in dump", pa);
	return -1;
}

int
_kvm_kvatop(kvm_t *kd, u_long va, paddr_t *pa)
{
	cpu_kcore_hdr_t *h = kd->cpu_data;
	uint64_t entry, table;
	off_t offset;
	int level;
	if (ISALIVE(kd)) {
		_kvm_err(kd, 0, "vatop called for live kernel");
		return 0;
	}
	if (va >= DMAP_MIN_ADDRESS && va < DMAP_MAX_ADDRESS) {
		*pa = va - DMAP_MIN_ADDRESS;
	} else {
		if (va < VM_MIN_KERNEL_ADDRESS || va >= VM_MAX_KERNEL_ADDRESS)
			goto invalid;
		table = h->pgdir_pa;
		for (level = 3; level >= 0; level--) {
			offset = _kvm_pa2off(kd, table + LA_PT_INDEX(va, level) * 8);
			if (offset == -1 || _kvm_pread(kd, kd->pmfd, &entry,
			    sizeof(entry), offset) != sizeof(entry))
				goto invalid;
			if (level) {
				if (!entry || (entry & ~LA_PTE_PA_MASK))
					goto invalid;
				table = entry;
			} else {
				if (!(entry & LA_PTE_PRESENT))
					goto invalid;
				*pa = (entry & LA_PTE_PA_MASK) | (va & PAGE_MASK);
			}
		}
	}
	if (_kvm_pa2off(kd, *pa) == -1)
		return 0;
	return PAGE_SIZE - (va & PAGE_MASK);
invalid:
	_kvm_err(kd, 0, "unmapped or unreadable kernel address %lx", va);
	return 0;
}
