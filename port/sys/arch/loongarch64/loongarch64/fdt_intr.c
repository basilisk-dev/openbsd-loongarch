/*	$OpenBSD: intr.c,v 1.17 2026/03/08 17:07:31 deraadt Exp $	*/

/*
 * Copyright (c) 2011 Dale Rahn <drahn@openbsd.org>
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

/* FDT controller cookies follow the upstream RISC-V ownership model.
 * Controllers must register before their consumers; no early preregistration.
 */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/malloc.h>
#include <machine/intr.h>
#include <dev/ofw/openfirm.h>

struct machine_intr_handle {
	struct interrupt_controller *ih_ic;
	void *ih_ih;
};
static LIST_HEAD(, interrupt_controller) interrupt_controllers =
    LIST_HEAD_INITIALIZER(interrupt_controllers);

int
loongarch_intr_get_parent(int node)
{
	uint32_t phandle;

	while (node) {
		phandle = OF_getpropint(node, "interrupt-parent", 0);
		if (phandle)
			return OF_getnodebyphandle(phandle);
		node = OF_parent(node);
		if (OF_getpropbool(node, "interrupt-controller"))
			return node;
	}

	return 0;
}

void
loongarch_intr_register_fdt(struct interrupt_controller *ic)
{
	struct interrupt_controller *other;

	ic->ic_cells = OF_getpropint(ic->ic_node, "#interrupt-cells", 0);
	ic->ic_phandle = OF_getpropint(ic->ic_node, "phandle", 0);
	KASSERT(ic->ic_cells > 0 && ic->ic_cells <= 4);
	KASSERT(ic->ic_phandle != 0);
	KASSERT(ic->ic_establish != NULL && ic->ic_disestablish != NULL);
	LIST_FOREACH(other, &interrupt_controllers, ic_list) {
		KASSERT(other->ic_node != ic->ic_node);
		KASSERT(other->ic_phandle != ic->ic_phandle);
	}
	LIST_INSERT_HEAD(&interrupt_controllers, ic, ic_list);
}

void *
loongarch_intr_establish_fdt(int node, int level, int (*func)(void *),
    void *cookie, char *name)
{
	return loongarch_intr_establish_fdt_idx(node, 0, level, func, cookie, name);
}

void *
loongarch_intr_establish_fdt_cpu(int node, int level, struct cpu_info *ci,
    int (*func)(void *), void *cookie, char *name)
{
	return loongarch_intr_establish_fdt_idx_cpu(node, 0, level, ci, func,
	    cookie, name);
}

void *
loongarch_intr_establish_fdt_idx(int node, int idx, int level, int (*func)(void *),
    void *cookie, char *name)
{
	return loongarch_intr_establish_fdt_idx_cpu(node, idx, level, NULL, func,
	    cookie, name);
}

void *
loongarch_intr_establish_fdt_idx_cpu(int node, int idx, int level,
    struct cpu_info *ci, int (*func)(void *), void *cookie, char *name)
{
	struct interrupt_controller *ic = NULL;
	int i, len, ncells, parent;
	int extended = 1;
	uint32_t *cell, *cells, phandle;
	struct machine_intr_handle *ih;
	void *val = NULL;

	if (idx < 0)
		return NULL;

	len = OF_getproplen(node, "interrupts-extended");
	if (len <= 0) {
		len = OF_getproplen(node, "interrupts");
		extended = 0;
	}
	if (len <= 0 || (len % sizeof(uint32_t) != 0))
		return NULL;

	/* Old style. */
	if (!extended) {
		parent = loongarch_intr_get_parent(node);
		LIST_FOREACH(ic, &interrupt_controllers, ic_list) {
			if (ic->ic_node == parent)
				break;
		}

		if (ic == NULL)
			return NULL;
	}

	cell = cells = malloc(len, M_TEMP, M_WAITOK);
	if (OF_getpropintarray(node, extended ? "interrupts-extended" :
	    "interrupts", cells, len) != len) {
		free(cells, M_TEMP, len);
		return NULL;
	}
	ncells = len / sizeof(uint32_t);

	for (i = 0; i <= idx && ncells > 0; i++) {
		if (extended) {
			phandle = cell[0];

			/* Handle "empty" phandle reference. */
			if (phandle == 0) {
				cell++;
				ncells--;
				continue;
			}

			LIST_FOREACH(ic, &interrupt_controllers, ic_list) {
				if (ic->ic_phandle == phandle)
					break;
			}

			if (ic == NULL)
				break;

			cell++;
			ncells--;
		}

		if (i == idx && ncells >= ic->ic_cells && ic->ic_establish) {
			val = ic->ic_establish(ic->ic_cookie, cell, level,
			    ci, func, cookie, name);
			break;
		}

		if (ncells < ic->ic_cells)
			break;
		cell += ic->ic_cells;
		ncells -= ic->ic_cells;
	}

	free(cells, M_TEMP, len);

	if (val == NULL)
		return NULL;

	ih = malloc(sizeof(*ih), M_DEVBUF, M_WAITOK);
	ih->ih_ic = ic;
	ih->ih_ih = val;

	return ih;
}

void
loongarch_intr_disestablish_fdt(void *cookie)
{
	struct machine_intr_handle *ih = cookie;
	struct interrupt_controller *ic = ih->ih_ic;

	ic->ic_disestablish(ih->ih_ih);
	free(ih, M_DEVBUF, sizeof(*ih));
}

void
loongarch_intr_enable_fdt(void *cookie)
{
	struct machine_intr_handle *ih = cookie;
	struct interrupt_controller *ic = ih->ih_ic;

	KASSERT(ic->ic_enable != NULL);
	ic->ic_enable(ih->ih_ih);
}

void
loongarch_intr_disable_fdt(void *cookie)
{
	struct machine_intr_handle *ih = cookie;
	struct interrupt_controller *ic = ih->ih_ic;

	KASSERT(ic->ic_disable != NULL);
	ic->ic_disable(ih->ih_ih);
}
