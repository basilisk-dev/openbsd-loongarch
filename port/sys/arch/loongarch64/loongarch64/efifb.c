/*	$OpenBSD: simplefb.c,v 1.23 2026/09/18 03:33:29 kettenis Exp $	*/
/*
 * Copyright (c) 2016 Mark Kettenis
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

/* LoongArch EFI framebuffer attachment, based on simplefb's rasops glue. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/device.h>
#include <uvm/uvm_extern.h>
#include <machine/bus.h>
#include <machine/bootinfo.h>
#include <machine/mainbus.h>
#include <dev/wscons/wsconsio.h>
#include <dev/wscons/wsdisplayvar.h>
#include <dev/rasops/rasops.h>
#include "ukbd.h"
#if NUKBD > 0
#include <dev/usb/ukbdvar.h>
#endif

#define EFIFB_COLS 160
#define EFIFB_ROWS 50
static struct loongarch_bootfb framebuffer;
static struct rasops_info console_ri;
static struct wsdisplay_charcell backing[EFIFB_COLS * EFIFB_ROWS];
static struct wsscreen_descr screen = { "std" };
static const struct wsscreen_descr *screens[] = { &screen };
static const struct wsscreen_list screen_list = { 1, screens };

static void
screen_init(struct rasops_info *ri)
{
	screen.capabilities = ri->ri_caps;
	screen.ncols = ri->ri_cols;
	screen.nrows = ri->ri_rows;
	screen.textops = &ri->ri_ops;
	screen.fontwidth = ri->ri_font->fontwidth;
	screen.fontheight = ri->ri_font->fontheight;
}

int
loongarch_efifb_cnattach(const struct loongarch_bootfb *fb)
{
	struct rasops_info *ri = &console_ri;
	bus_space_handle_t handle;
	uint32_t attr;

	if (!loongarch_bootfb_valid(fb))
		return EINVAL;
	if (bus_space_map(&loongarch64_bs_tag, fb->address, fb->size,
	    BUS_SPACE_MAP_LINEAR, &handle))
		return ENXIO;
	framebuffer = *fb;
	ri->ri_bits = bus_space_vaddr(&loongarch64_bs_tag, handle);
	ri->ri_width = fb->width;
	ri->ri_height = fb->height;
	ri->ri_stride = fb->stride;
	ri->ri_depth = 32;
	ri->ri_rnum = ri->ri_gnum = ri->ri_bnum = 8;
	ri->ri_rpos = ffs(fb->red) - 1;
	ri->ri_gpos = ffs(fb->green) - 1;
	ri->ri_bpos = ffs(fb->blue) - 1;
	ri->ri_flg = RI_CENTER | RI_CLEAR | RI_FULLCLEAR | RI_WRONLY;
	ri->ri_bs = backing;
	rasops_init(ri, EFIFB_ROWS, EFIFB_COLS);
	screen_init(ri);
	ri->ri_ops.pack_attr(ri, 0, 0, 0, &attr);
	wsdisplay_cnattach(&screen, ri, 0, 0, attr);
#if NUKBD > 0
	ukbd_cnattach();
#endif
	return 0;
}

static int
efifb_ioctl(void *v, u_long cmd, caddr_t data, int flag, struct proc *p)
{
	struct rasops_info *ri = v;
	struct wsdisplay_fbinfo *info;
	switch (cmd) {
	case WSDISPLAYIO_GTYPE:
		*(u_int *)data = WSDISPLAY_TYPE_EFIFB;
		return 0;
	case WSDISPLAYIO_GINFO:
		info = (struct wsdisplay_fbinfo *)data;
		info->width = ri->ri_width;
		info->height = ri->ri_height;
		info->depth = ri->ri_depth;
		info->stride = ri->ri_stride;
		info->offset = framebuffer.address & PAGE_MASK;
		info->cmsize = 0;
		return 0;
	case WSDISPLAYIO_LINEBYTES:
		*(u_int *)data = ri->ri_stride;
		return 0;
	case WSDISPLAYIO_GETSUPPORTEDDEPTH:
		*(u_int *)data = WSDISPLAYIO_DEPTH_24_32;
		return 0;
	case WSDISPLAYIO_SMODE:
		return 0;
	default:
		return -1;
	}
}

static paddr_t
efifb_mmap(void *v, off_t off, int prot)
{
	if (off < 0 || (uint64_t)off >= framebuffer.size +
	    (framebuffer.address & PAGE_MASK))
		return -1;
	return (trunc_page(framebuffer.address) + off) | PMAP_NOCACHE;
}

static int
efifb_alloc_screen(void *v, const struct wsscreen_descr *type,
    void **cookie, int *x, int *y, uint32_t *attr)
{
	return rasops_alloc_screen(v, cookie, x, y, attr);
}

static const struct wsdisplay_accessops accessops = {
	.ioctl = efifb_ioctl,
	.mmap = efifb_mmap,
	.alloc_screen = efifb_alloc_screen,
	.free_screen = rasops_free_screen,
	.show_screen = rasops_show_screen,
	.getchar = rasops_getchar,
	.load_font = rasops_load_font,
	.list_font = rasops_list_font,
	.scrollback = rasops_scrollback,
};

static int
efifb_match(struct device *parent, void *match, void *aux)
{
	struct mainbus_attach_args *ma = aux;
	return !strcmp(ma->ma_name, "efifb") && framebuffer.address != 0;
}

static void
efifb_attach(struct device *parent, struct device *self, void *aux)
{
	struct rasops_info *ri = &console_ri;
	struct wsemuldisplaydev_attach_args waa;
	uint32_t attr;
	int col = ri->ri_ccol, row = ri->ri_crow;

	printf(": %dx%d, %dbpp\n", ri->ri_width, ri->ri_height, ri->ri_depth);
	ri->ri_flg &= ~RI_CLEAR;
	ri->ri_flg |= RI_VCONS;
	rasops_init(ri, EFIFB_ROWS, EFIFB_COLS);
	screen_init(ri);
	ri->ri_ops.pack_attr(ri->ri_active, 0, 0, 0, &attr);
	wsdisplay_cnattach(&screen, ri->ri_active, col, row, attr);
	memset(&waa, 0, sizeof(waa));
	waa.console = 1;
	waa.scrdata = &screen_list;
	waa.accessops = &accessops;
	waa.accesscookie = ri;
	config_found_sm(self, &waa, wsemuldisplaydevprint, wsemuldisplaydevsubmatch);
}

const struct cfattach efifb_ca = {
	sizeof(struct device), efifb_match, efifb_attach
};
struct cfdriver efifb_cd = { NULL, "efifb", DV_DULL };
