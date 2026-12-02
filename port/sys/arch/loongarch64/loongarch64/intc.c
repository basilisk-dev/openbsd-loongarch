/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/bus.h>
#include <machine/intc.h>
#include <machine/ipi.h>

#ifdef MULTIPROCESSOR
#error "External interrupt handler tables need SMP synchronization"
#endif

/* QEMU virt PCH PIC -> EIOINTC -> CPU HWI1 (ESTAT bit 3).
 * Register interface checked against QEMU v11.0.1 loongarch_{pch_pic,extioi}.
 * Vectors 0-31 are level-high PIC inputs; 32-255 are MSI messages.
 * Four shared handlers per input; overflow is reported as failure.
 * The shared CPU input is masked at IPL_BIO. Each callback runs at its own
 * IPL, necessarily >= IPL_BIO. This conservatively delays higher-priority
 * sources while BIO is masked; per-source IPL masking is future work.
 */
#define PIC_MASK 0x20
#define PIC_EDGE 0x60
#define PIC_CLEAR 0x80
#define PIC_VECTOR 0x200
#define PIC_POLARITY 0x3e0
#define EIO_IPMAP 0xc0
#define EIO_ENABLE 0x200
#define EIO_COREISR 0x400
#define EIO_COREMAP 0x800
#define CPU_INPUT 3

struct external_handler {
	int (*func)(void *);
	void *arg;
	int level;
	int flags;
	unsigned int irq;
};
static struct external_handler handlers[256][4];
static bus_space_handle_t pic;
static unsigned long eio;
static uint32_t enabled[8];
static int initialized;

static uint32_t
io_read(unsigned long addr)
{
	unsigned long value;
	__asm__ volatile("iocsrrd.w %0, %1" : "=r"(value) : "r"(addr) : "memory");
	return value;
}
static void
io_write(unsigned long addr, uint32_t value)
{
	__asm__ volatile("dbar 0; iocsrwr.w %0, %1; dbar 0" ::
	    "r"((unsigned long)value), "r"(addr) : "memory");
}

static void
external_dispatch(void *arg, struct trapframe *tf)
{
	unsigned int bank, irq, i;
	unsigned long state;
	int oldipl;

	for (bank = 0; bank < 8; bank++) {
		uint32_t pending = io_read(eio + EIO_COREISR + bank * 4) & enabled[bank];
		while (pending) {
			unsigned int bitno = ffs(pending) - 1;
			uint32_t bit = 1U << bitno;
			pending &= ~bit;
			irq = bank * 32 + bitno;
			state = intr_disable();
			if (bank == 0)
				io_write(eio + EIO_ENABLE, enabled[0] & ~bit);
			else
				/* Ack messages before dispatch so new messages remain pending. */
				io_write(eio + EIO_COREISR + bank * 4, bit);
			intr_restore(state);
			for (i = 0; i < 4; i++) {
				struct external_handler *ih = &handlers[irq][i];
				if (!ih->func)
					continue;
				oldipl = splraise(ih->level);
#ifdef MULTIPROCESSOR
				/* Follow MI driver locking conventions used by plic(4).
				 * IPL_SCHED already excludes unsafe interrupt work.
				 */
				int need_lock = !(ih->flags & IPL_MPSAFE) &&
				    oldipl < IPL_SCHED;
				if (need_lock)
					KERNEL_LOCK();
#endif
				(void)ih->func(ih->arg);
#ifdef MULTIPROCESSOR
				if (need_lock)
					KERNEL_UNLOCK();
#endif
				splx(oldipl);
			}
			if (bank == 0) {
				state = intr_disable();
				io_write(eio + EIO_COREISR, bit);
				/* Replay a wired source still asserted after its callback. */
				io_write(eio + EIO_ENABLE, enabled[0]);
				intr_restore(state);
			}
		}
	}
}

void
loongarch_intc_init(bus_addr_t pic_pa, unsigned long eio_base)
{
	unsigned long state = intr_disable(), misc;
	unsigned int i;

	KASSERT(!initialized && curcpu()->ci_hwid == 0);
	if (bus_space_map(&loongarch64_bs_tag, pic_pa, 0x400, 0, &pic))
		panic("intc: cannot map PIC");
	eio = eio_base;
	bus_space_write_8(&loongarch64_bs_tag, pic, PIC_MASK, ~0ULL);
	bus_space_write_8(&loongarch64_bs_tag, pic, PIC_EDGE, 0);
	bus_space_write_8(&loongarch64_bs_tag, pic, PIC_POLARITY, 0);
	bus_space_write_8(&loongarch64_bs_tag, pic, PIC_CLEAR, ~0ULL);
	for (i = 0; i < 8; i++) {
		io_write(eio + EIO_ENABLE + i * 4, 0);
		io_write(eio + EIO_COREISR + i * 4, ~0U);
	}
	/* Each byte selects an IP for a group of 32 vectors (one-hot IP1). */
	io_write(eio + EIO_IPMAP, 0x02020202);
	io_write(eio + EIO_IPMAP + 4, 0x02020202);
	for (i = 0; i < 32; i++)
		bus_space_write_1(&loongarch64_bs_tag, pic, PIC_VECTOR + i, i);
	for (i = 0; i < 64; i++)
		io_write(eio + EIO_COREMAP + i * 4, 0x01010101);
	__asm__ volatile("iocsrrd.d %0, %1" : "=r"(misc) : "r"(0x420UL));
	misc |= 1UL << 48;
	__asm__ volatile("iocsrwr.d %0, %1" :: "r"(misc), "r"(0x420UL) : "memory");
	loongarch_cpu_intr_establish(CPU_INPUT, IPL_BIO, external_dispatch, NULL);
	initialized = 1;
	intr_restore(state);
}

void *
loongarch_intc_establish(unsigned int irq, int level, int (*fn)(void *), void *arg)
{
	unsigned long state;
	unsigned int i;
	struct external_handler *ih;
	int flags = level & IPL_MPSAFE;

	level &= IPL_IRQMASK;
	if (!initialized || irq >= 256 || level < IPL_BIO || level > IPL_HIGH || !fn)
		return NULL;
	KASSERT(curcpu()->ci_idepth == 0);
	state = intr_disable();
	if (irq >= 32 && handlers[irq][0].func) {
		intr_restore(state);
		return NULL;
	}
	for (i = 0; i < 4 && handlers[irq][i].func; i++)
		;
	if (i == 4) {
		intr_restore(state);
		return NULL;
	}
	ih = &handlers[irq][i];
	*ih = (struct external_handler){fn, arg, level, flags, irq};
	enabled[irq / 32] |= 1U << (irq % 32);
	io_write(eio + EIO_ENABLE + (irq / 32) * 4, enabled[irq / 32]);
	if (irq < 32)
		bus_space_write_8(&loongarch64_bs_tag, pic, PIC_MASK, ~(uint64_t)enabled[0]);
	intr_restore(state);
	return ih;
}

void
loongarch_intc_disestablish(void *cookie)
{
	struct external_handler *ih = cookie;
	unsigned long state;
	unsigned int i, irq;
	int remaining = 0;

	KASSERT(curcpu()->ci_idepth == 0);
	KASSERT((vaddr_t)ih >= (vaddr_t)handlers &&
	    (vaddr_t)ih < (vaddr_t)handlers + sizeof(handlers) &&
	    ((vaddr_t)ih - (vaddr_t)handlers) % sizeof(*ih) == 0 && ih->func);
	state = intr_disable();
	irq = ih->irq;
	ih->func = NULL;
	for (i = 0; i < 4; i++)
		remaining |= handlers[irq][i].func != NULL;
	if (!remaining) {
		enabled[irq / 32] &= ~(1U << (irq % 32));
		if (irq < 32)
			bus_space_write_8(&loongarch64_bs_tag, pic, PIC_MASK, ~(uint64_t)enabled[0]);
		io_write(eio + EIO_ENABLE + (irq / 32) * 4, enabled[irq / 32]);
		/* COREISR is CPU-local, but device interrupts target CPU0.
		 * A caller on an AP must not acknowledge its own register bank.
		 */
		loongarch_iocsr_write32(0, eio + EIO_COREISR + (irq / 32) * 4,
		    1U << (irq % 32));
	}
	intr_restore(state);
}
