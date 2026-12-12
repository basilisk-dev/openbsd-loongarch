/*	$OpenBSD: acpi_machdep.c,v 1.22 2024/05/22 05:51:49 jsg Exp $	*/
/*
 * Copyright (c) 2018 Mark Kettenis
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

#include <sys/param.h>
#include <sys/device.h>
#include <sys/malloc.h>
#include <sys/systm.h>

#include <uvm/uvm_extern.h>

#include <machine/apmvar.h>
#include <machine/bus.h>
#include <machine/mainbus.h>
#include <machine/acpi_boot.h>
#include <machine/intc.h>
#include <machine/atomic.h>


#include <dev/acpi/acpivar.h>
#include <dev/acpi/acpireg.h>
#include <dev/acpi/dsdt.h>

extern paddr_t loongarch_acpi_rsdp;

int	pwr_action = 1;
/* Suspend/resume is not implemented; closing a lid must not request it. */
int	lid_action = 0;
int	cpu_suspended = 0;

int	acpi_mainbus_match(struct device *, void *, void *);
void	acpi_mainbus_attach(struct device *, struct device *, void *);

const struct cfattach acpi_mainbus_ca = {
	sizeof(struct acpi_softc), acpi_mainbus_match, acpi_mainbus_attach
};

int
acpi_mainbus_match(struct device *parent, void *match, void *aux)
{
	struct mainbus_attach_args *ma = aux;

	return loongarch_acpi_platform && !strcmp(ma->ma_name, "acpi");
}

void
acpi_mainbus_attach(struct device *parent, struct device *self, void *aux)
{
	struct acpi_softc *sc = (struct acpi_softc *)self;
	struct mainbus_attach_args *ma = aux;
	bus_dma_tag_t dmat;

	sc->sc_iot = ma->ma_iot;
	sc->sc_memt = ma->ma_iot;
	sc->sc_ci_dmat = ma->ma_dmat;

	/* Create coherent DMA tag. */
	dmat = malloc(sizeof(*sc->sc_cc_dmat), M_DEVBUF, M_WAITOK | M_ZERO);
	memcpy(dmat, ma->ma_dmat, sizeof(*dmat));
	dmat->_flags |= BUS_DMA_COHERENT;
	sc->sc_cc_dmat = dmat;
	for (unsigned int i = 0; i < loongarch_acpi_pci.nentries; i++) {
		const struct la_acpi_ecam *e = &loongarch_acpi_pci.entries[i];
		pci_mcfg_init(sc->sc_memt, e->base, e->segment, e->first, e->last);
	}

	acpi_attach_common(sc, loongarch_acpi_rsdp);
}

int
acpi_map(paddr_t pa, size_t len, struct acpi_mem_map *handle)
{
	paddr_t pgpa, endpa;
	vaddr_t va;
	if (!pa || !len || pa >= (1ULL << 48) ||
	    len > (1ULL << 48) - pa)
		return EINVAL;
	pgpa = trunc_page(pa);
	endpa = round_page(pa + len);
	va = (vaddr_t)km_alloc(endpa - pgpa, &kv_any, &kp_none, &kd_nowait);
	if (!va)
		return ENOMEM;
	handle->baseva = va;
	handle->va = (uint8_t *)(va + (pa & PAGE_MASK));
	handle->vsize = endpa - pgpa;
	handle->pa = pa;
	while (pgpa < endpa) {
		pmap_kenter_pa(va, pgpa, PROT_READ | PROT_WRITE);
		va += PAGE_SIZE;
		pgpa += PAGE_SIZE;
	}
	pmap_update(pmap_kernel());
	return 0;
}

void
acpi_unmap(struct acpi_mem_map *handle)
{
	pmap_kremove(handle->baseva, handle->vsize);
	pmap_update(pmap_kernel());
	km_free((void *)handle->baseva, handle->vsize, &kv_any, &kp_none);
}

int
acpi_bus_space_map(bus_space_tag_t t, bus_addr_t addr, bus_size_t size,
    int flags, bus_space_handle_t *bshp)
{
	return bus_space_map(t, addr, size, flags, bshp);
}

void
acpi_bus_space_unmap(bus_space_tag_t t, bus_space_handle_t bsh,
    bus_size_t size)
{
	bus_space_unmap(t, bsh, size);
}

/* ACPI global lock: bit zero is Pending, bit one is Owned. */
int
acpi_acquire_glk(uint32_t *lock)
{
	uint32_t before, after;
	do {
		before = *lock;
		after = (before & ~1U) | 2U;
		if (before & 2U)
			after |= 1U;
	} while (!__atomic_compare_exchange_n(lock, &before, after, 0,
	    __ATOMIC_SEQ_CST, __ATOMIC_SEQ_CST));
	return !(after & 1U);
}

int
acpi_release_glk(uint32_t *lock)
{
	uint32_t before;
	do {
		before = *lock;
	} while (!__atomic_compare_exchange_n(lock, &before, before & ~3U, 0,
	    __ATOMIC_SEQ_CST, __ATOMIC_SEQ_CST));
	return before & 1U;
}

void
acpi_attach_machdep(struct acpi_softc *sc)
{
	if (!sc->sc_hw_reduced) {
		/* The LoongArch PCH presents SCI as level/high, like its
		 * direct PCI GSIs; the FADT supplies the interrupt number. */
		sc->sc_interrupt = acpi_intr_establish(sc->sc_fadt->sci_int,
		    0, IPL_BIO, acpi_interrupt, sc,
		    sc->sc_dev.dv_xname);
		if (sc->sc_interrupt == NULL)
			printf("%s: cannot establish SCI interrupt\n", sc->sc_dev.dv_xname);
	}
}

void *
acpi_intr_establish(int irq, int flags, int level,
    int (*func)(void *), void *arg, const char *name)
{
	return loongarch_intc_establish_gsi(irq,
	    !!(flags & LR_EXTIRQ_MODE), !!(flags & LR_EXTIRQ_POLARITY),
	    level, func, arg);
}

void
acpi_intr_disestablish(void *cookie)
{
	loongarch_intc_disestablish(cookie);
}

bus_dma_tag_t
acpi_iommu_device_map(struct aml_node *node, bus_dma_tag_t dmat)
{
	/* No firmware IOMMU translation is installed by this port yet. */
	return dmat;
}
