/*	$OpenBSD: fdt.h,v 1.4 2022/05/30 17:39:09 kettenis Exp $	*/

/*
 * Copyright (c) 2016 Patrick Wildt <patrick@blueri.se>
 *
 * Permission to use, copy, modify, and distribute this software for any
 * purpose with or without fee is hereby granted, provided that the above
 * copyright notice and this permission notice appear in all copies.
 *
 * THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
 * WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
 * MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
 * ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
 * WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
 * ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
 * OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
 */

#ifndef _LOONGARCH64_FDT_H_
#define _LOONGARCH64_FDT_H_

#include <machine/bus.h>
#include <machine/intr.h>

struct fdt_attach_args {
	const char		*fa_name;
	int			 fa_node;
	bus_space_tag_t		 fa_iot;
	bus_dma_tag_t		 fa_dmat;
	struct fdt_reg		*fa_reg;
	int			 fa_nreg;
	uint32_t		*fa_intr;
	int			 fa_nintr;
	int			 fa_acells;
	int			 fa_scells;
};

/* Device discovery currently attaches QEMU devices through mainbus. */
#define fdt_intr_register loongarch_intr_register_fdt
#define fdt_intr_get_parent loongarch_intr_get_parent
#define fdt_intr_establish loongarch_intr_establish_fdt
#define fdt_intr_establish_idx loongarch_intr_establish_fdt_idx
#define fdt_intr_establish_idx_cpu loongarch_intr_establish_fdt_idx_cpu
#define fdt_intr_enable loongarch_intr_enable_fdt
#define fdt_intr_disable loongarch_intr_disable_fdt
#define fdt_intr_disestablish loongarch_intr_disestablish_fdt
#endif
