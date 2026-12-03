/*	$OpenBSD: rbus_machdep.c,v 1.13 2015/03/14 03:38:46 jsg Exp $	*/
/*	$NetBSD: rbus_machdep.c,v 1.2 1999/10/15 06:43:06 haya Exp $	*/

/*
 * Copyright (c) 1999
 *     HAYAKAWA Koichi.  All rights reserved.
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions
 * are met:
 * 1. Redistributions of source code must retain the above copyright
 *    notice, this list of conditions and the following disclaimer.
 * 2. Redistributions in binary form must reproduce the above copyright
 *    notice, this list of conditions and the following disclaimer in the
 *    documentation and/or other materials provided with the distribution.
 *
 * THIS SOFTWARE IS PROVIDED BY THE AUTHOR ``AS IS'' AND ANY EXPRESS OR
 * IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES
 * OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED.
 * IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY DIRECT, INDIRECT,
 * INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT
 * NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
 * DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
 * THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
 * (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF
 * THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
 */

#include <sys/param.h>
#include <sys/systm.h>
#include <sys/extent.h>

#include <machine/bus.h>
#include <machine/vmparam.h>
#include <dev/cardbus/rbus.h>
#include <dev/pci/pcivar.h>

static struct rbustag rbus_null;

static rbus_tag_t
loongarch_rbus_parent(bus_space_tag_t bt, struct extent *ex)
{
	bus_addr_t end;

	if (ex == NULL)
		return &rbus_null;
	/* CardBus bridge windows have 32-bit base/limit registers. */
	end = MIN(ex->ex_end, 0xffffffffUL);
	if (ex->ex_start > end)
		return &rbus_null;
	/* rbus uses an inclusive end, unlike a byte-count mapping size. */
	return rbus_new_root_share(bt, ex, ex->ex_start, end - ex->ex_start);
}

rbus_tag_t
rbus_pccbb_parent_mem(struct device *self, struct pci_attach_args *pa)
{
	/* Share the PCI allocator: firmware holes and existing BARs stay busy. */
	return loongarch_rbus_parent(pa->pa_memt, pa->pa_memex);
}

rbus_tag_t
rbus_pccbb_parent_io(struct device *self, struct pci_attach_args *pa)
{
	return loongarch_rbus_parent(pa->pa_iot, pa->pa_ioex);
}

void
loongarch_rbus_unmap(bus_space_tag_t bt, bus_space_handle_t h,
    bus_size_t size, bus_addr_t *addrp)
{
	bus_addr_t mask = DMAP_MAX_ADDRESS - DMAP_MIN_ADDRESS - 1;
	bus_addr_t pa = h & mask;

	/* PCI tags use generic_space_map, including translated I/O windows. */
	KASSERT(bt->_space_map == generic_space_map);
	KASSERT((h & ~mask) == DMAP_MIN_ADDRESS ||
	    (h & ~mask) == IO_DMAP_BASE);
	KASSERT(pa >= bt->bus_base);
	*addrp = pa - bt->bus_base;
	bus_space_unmap(bt, h, size);
}

void
pccbb_attach_hook(struct device *parent, struct device *self,
    struct pci_attach_args *pa)
{
	/* Bus numbers and routing are handled by pccbb and the PCI chipset. */
}
