/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/mutex.h>
#include <machine/bus.h>
#include <machine/intc.h>
#include <machine/ipi.h>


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
	unsigned int running;
	int retiring;
};
static struct external_handler handlers[256][4];
static bus_space_handle_t pic;
static unsigned long eio;
static uint32_t enabled[8];
static int initialized;
static uint32_t wired_active;
#ifdef MULTIPROCESSOR
static struct mutex handler_lock;
#endif

static unsigned long
intc_lock(void)
{
	unsigned long state = intr_disable();
#ifdef MULTIPROCESSOR
	mtx_enter(&handler_lock);
#endif
	return state;
}

static void
intc_unlock(unsigned long state)
{
#ifdef MULTIPROCESSOR
	mtx_leave(&handler_lock);
#endif
	intr_restore(state);
}

/* The following table operations require intc_lock(). Retiring slots remain
 * reserved until CPU0 has passed the callback barrier, even with func NULL.
 */
static struct external_handler *
handler_reserve(unsigned int irq, int level, int flags,
    int (*fn)(void *), void *arg)
{
	unsigned int i;
	if (irq >= 32 && (handlers[irq][0].func || handlers[irq][0].retiring))
		return NULL;
	for (i = 0; i < 4; i++)
		if (!handlers[irq][i].func && !handlers[irq][i].retiring)
			break;
	if (i == 4)
		return NULL;
	struct external_handler *ih = &handlers[irq][i];
	KASSERT(ih->running == 0);
	*ih = (struct external_handler){ .func = fn, .arg = arg,
	    .level = level, .flags = flags, .irq = irq };
	return ih;
}

static int
handler_acquire(struct external_handler *ih, struct external_handler *snapshot)
{
	if (!ih->func)
		return 0;
	KASSERT(!ih->retiring);
	ih->running++;
	*snapshot = *ih;
	return 1;
}

static void
handler_release(struct external_handler *ih)
{
	KASSERT(ih->running > 0);
	ih->running--;
}

static void
handler_retire(struct external_handler *ih)
{
	KASSERT(ih->func && !ih->retiring);
	ih->retiring = 1;
	ih->func = NULL;
}

static void
handler_free(struct external_handler *ih)
{
	KASSERT(ih->retiring && !ih->func && ih->running == 0);
	*ih = (struct external_handler){0};
}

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

/* Serialize software and hardware enable masks together. A concurrent attach
 * must not unmask a wired source while its CPU0 callback is still servicing it.
 */
static void
update_enable(unsigned int bank)
{
	io_write(eio + EIO_ENABLE + bank * 4,
	    enabled[bank] & (bank == 0 ? ~wired_active : ~0U));
	if (bank == 0)
		bus_space_write_8(&loongarch64_bs_tag, pic, PIC_MASK,
		    ~(uint64_t)enabled[0]);
}

static void
external_dispatch(void *arg, struct trapframe *tf)
{
	unsigned int bank, irq, i;
	unsigned long state;
	int oldipl;

	KASSERT(curcpu()->ci_hwid == 0);
	for (bank = 0; bank < 8; bank++) {
		state = intc_lock();
		uint32_t pending = io_read(eio + EIO_COREISR + bank * 4) & enabled[bank];
		intc_unlock(state);
		while (pending) {
			unsigned int bitno = ffs(pending) - 1;
			uint32_t bit = 1U << bitno;
			pending &= ~bit;
			irq = bank * 32 + bitno;
			state = intc_lock();
			/* Teardown may have cleared this source since the bank read. */
			if (!(io_read(eio + EIO_COREISR + bank * 4) & enabled[bank] & bit)) {
				intc_unlock(state);
				continue;
			}
			if (bank == 0) {
				wired_active |= bit;
				update_enable(0);
			} else {
				/* Ack messages before dispatch so new messages remain pending. */
				io_write(eio + EIO_COREISR + bank * 4, bit);
			}
			intc_unlock(state);
			for (i = 0; i < 4; i++) {
				struct external_handler *ih = &handlers[irq][i], snapshot;
				state = intc_lock();
				int acquired = handler_acquire(ih, &snapshot);
				intc_unlock(state);
				if (!acquired)
					continue;
				oldipl = splraise(snapshot.level);
#ifdef MULTIPROCESSOR
				int need_lock = !(snapshot.flags & IPL_MPSAFE) &&
				    oldipl < IPL_SCHED;
				if (need_lock)
					KERNEL_LOCK();
#endif
				(void)snapshot.func(snapshot.arg);
#ifdef MULTIPROCESSOR
				if (need_lock)
					KERNEL_UNLOCK();
#endif
				state = intc_lock();
				handler_release(ih);
				intc_unlock(state);
				splx(oldipl);
			}
			if (bank == 0) {
				state = intc_lock();
				io_write(eio + EIO_COREISR, bit);
				wired_active &= ~bit;
				/* Replay an asserted source only if a handler still exists. */
				update_enable(0);
				intc_unlock(state);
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
#ifdef MULTIPROCESSOR
	mtx_init(&handler_lock, IPL_HIGH);
#endif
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
	struct external_handler *ih;
	int flags = level & IPL_MPSAFE;

	level &= IPL_IRQMASK;
	if (!initialized || irq >= 256 || level < IPL_BIO || level > IPL_HIGH || !fn)
		return NULL;
	KASSERT(curcpu()->ci_idepth == 0);
	state = intc_lock();
	ih = handler_reserve(irq, level, flags, fn, arg);
	if (ih != NULL) {
		enabled[irq / 32] |= 1U << (irq % 32);
		update_enable(irq / 32);
	}
	intc_unlock(state);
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
	    ((vaddr_t)ih - (vaddr_t)handlers) % sizeof(*ih) == 0);
	state = intc_lock();
	irq = ih->irq;
	handler_retire(ih);
	for (i = 0; i < 4; i++)
		remaining |= handlers[irq][i].func != NULL;
	if (!remaining) {
		enabled[irq / 32] &= ~(1U << (irq % 32));
		update_enable(irq / 32);
		/* COREISR is CPU-local, but device interrupts target CPU0. */
		loongarch_iocsr_write32(0, eio + EIO_COREISR + (irq / 32) * 4,
		    1U << (irq % 32));
	}
	intc_unlock(state);
	/* Restore caller IPL/IRQ state and drop the controller lock before the
	 * scheduler barrier. Remote callers must be in sleepable process context.
	 * The slot stays reserved while an already-captured callback finishes.
	 */
	intr_barrier(cookie);
	state = intc_lock();
	handler_free(ih);
	intc_unlock(state);
}
