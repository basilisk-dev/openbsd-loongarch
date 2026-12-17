/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#if defined(RAMDISK_HOOKS) && defined(LOONGARCH_IRQ_DIAGNOSTIC)
#include <sys/timeout.h>
#endif
#include <sys/mutex.h>
#include <machine/bus.h>
#include <machine/intc.h>
#include <machine/ipi.h>
#include <machine/acpi_boot.h>


/* Loongson bridge PIC -> EIOINTC -> firmware-selected CPU input.
 * The legacy FDT path retains QEMU's 32 wired inputs and MSI range.
 * ACPI supplies controller addresses, cascade, GSI base and MSI range;
 * the version-one bridge identification register supplies its input count.
 * Four shared handlers per input; overflow is reported as failure.
 * The shared CPU input is masked at IPL_BIO. Each callback runs at its own
 * IPL, necessarily >= IPL_BIO. This conservatively delays higher-priority
 * sources while BIO is masked; per-source IPL masking is future work.
 */
#define PIC_MASK 0x20
#define PIC_EDGE 0x60
#define PIC_CLEAR 0x80
#define PIC_AUTO0 0xc0
#define PIC_AUTO1 0xe0
#define PIC_ROUTE 0x100
#define PIC_VECTOR 0x200
#define PIC_IRR 0x380
#define PIC_ISR 0x3a0
#define PIC_POLARITY 0x3e0
#define EIO_IPMAP 0xc0
#define EIO_ENABLE 0x200
#define EIO_ISR 0x300
#define EIO_COREISR 0x400
#define EIO_COREMAP 0x800
#define CPU_INPUT 3
#define PIC_HTMSI_ENABLE 0x40
#define EIO_NODEMAP 0xa0
#define EIO_BOUNCE 0x280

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
static uint32_t wired_active[2];
static uint32_t wired_unmasked[2];
static unsigned int wired_count = 32, gsi_base, target_cpu;
static uint64_t wired_edges, wired_polarity;
static unsigned int msi_first = 32, msi_count = 224;
bus_addr_t loongarch_msi_address;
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
	if (irq >= wired_count && (handlers[irq][0].func || handlers[irq][0].retiring))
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

/* Bridge bitmaps are pairs of 32-bit registers, including HT message
 * enable. Use the documented width, as Linux's PCH PIC driver does;
 * a native 64-bit MMIO transaction need not update both registers.
 * Reads of live status are diagnostic snapshots, not atomic 64-bit reads.
 */
#if defined(RAMDISK_HOOKS) && defined(LOONGARCH_IRQ_DIAGNOSTIC)
static uint64_t
pic_read_bitmap(unsigned int offset)
{
	uint32_t low = bus_space_read_4(&loongarch64_bs_tag, pic, offset);
	uint32_t high = bus_space_read_4(&loongarch64_bs_tag, pic, offset + 4);

	return low | ((uint64_t)high << 32);
}
#endif

static void
pic_write_bitmap(unsigned int offset, uint64_t value)
{
	bus_space_write_4(&loongarch64_bs_tag, pic, offset, (uint32_t)value);
	bus_space_write_4(&loongarch64_bs_tag, pic, offset + 4, value >> 32);
}

#if defined(RAMDISK_HOOKS) && defined(LOONGARCH_IRQ_DIAGNOSTIC)
static struct timeout intc_diag_timer;
static unsigned long intc_diag_dispatches, intc_diag_calls[8];
static unsigned int intc_diag_round;

/* One reserved MSI vector, retained until reboot so a late probe cannot
 * call a device handler. This diagnostic never services a device by polling.
 * Physical EXT_IOI_send bypasses the bridge; QEMU implements the MSI doorbell
 * instead. The source is printed because the two paths test different links.
 */
static void *intc_probe_cookie;
static unsigned int intc_probe_vector, intc_probe_sent, intc_probe_hits;
static int intc_probe_virtual;
static bus_space_handle_t intc_probe_doorbell;

static int
intc_probe_intr(void *arg)
{
	(void)arg;
	intc_probe_hits++;
	return 1;
}

static void
intc_probe_init(void)
{
	uint32_t features = io_read(0x8);

	if (!(features & (1U << 3))) {
		printf("IRQ_PROBE unavailable: no EIO feature\n");
		return;
	}
	intc_probe_virtual = !!(features & (1U << 11));
	if (intc_probe_virtual && bus_space_map(&loongarch64_bs_tag,
	    loongarch_msi_address, 4, 0, &intc_probe_doorbell)) {
		printf("IRQ_PROBE unavailable: cannot map virtual MSI doorbell\n");
		return;
	}
	intc_probe_cookie = loongarch_intc_msi_establish(IPL_BIO | IPL_MPSAFE,
	    intc_probe_intr, NULL, &intc_probe_vector);
	if (!intc_probe_cookie) {
		if (intc_probe_virtual)
			bus_space_unmap(&loongarch64_bs_tag, intc_probe_doorbell, 4);
		printf("IRQ_PROBE unavailable: no free MSI vector\n");
	}
}

static void
intc_probe_send(void)
{
	if (!intc_probe_cookie || intc_probe_sent)
		return;
	intc_probe_sent = 1;
	printf("IRQ_PROBE vector=%u source=%s sent=1\n", intc_probe_vector,
	    intc_probe_virtual ? "virtual-msi" : "iocsr-1140");
	if (intc_probe_virtual)
		bus_space_write_4(&loongarch64_bs_tag, intc_probe_doorbell, 0,
		    intc_probe_vector);
	else
		io_write(0x1140, intc_probe_vector);
}

static void
intc_diag(void *arg)
{
	unsigned int bank;
	uint32_t pending, global;
	unsigned long misc;
	(void)arg;
	printf("IRQ_DIAG round=%u dispatch=%lu\n", ++intc_diag_round,
	    intc_diag_dispatches);
	printf("IRQ_DIAG pic_irr=%016llx pic_isr=%016llx polarity=%016llx\n",
	    (unsigned long long)pic_read_bitmap(PIC_IRR),
	    (unsigned long long)pic_read_bitmap(PIC_ISR),
	    (unsigned long long)pic_read_bitmap(PIC_POLARITY));
	__asm__ volatile("iocsrrd.d %0, %1" : "=r"(misc) : "r"(0x420UL));
	printf("IRQ_DIAG ecfg=%lx estat=%lx misc=%016lx\n",
	    csr_read(LA_CSR_ECFG), csr_read(LA_CSR_ESTAT), misc);
	printf("IRQ_DIAG auto0=%016llx auto1=%016llx\n",
	    (unsigned long long)pic_read_bitmap(PIC_AUTO0),
	    (unsigned long long)pic_read_bitmap(PIC_AUTO1));
	for (bank = 0; bank < 8; bank++) {
		pending = io_read(eio + EIO_COREISR + bank * 4);
		global = io_read(eio + EIO_ISR + bank * 4);
		if (!enabled[bank] && !pending && !global)
			continue;
		printf("IRQ_DIAG bank=%u enabled=%08x pending=%08x calls=%lu bounce=%08x\n",
		    bank, enabled[bank], pending,
		    intc_diag_calls[bank], io_read(eio + EIO_BOUNCE + bank * 4));
		printf("IRQ_DIAG bank=%u global=%08x hw_enable=%08x coremap=%08x\n", bank,
		    global, io_read(eio + EIO_ENABLE + bank * 4),
		    io_read(eio + EIO_COREMAP + bank * 32));
	}
	printf("IRQ_DIAG ipmap=%08x nodemap=%08x mask=%016llx htmsi=%016llx\n",
	    io_read(eio + EIO_IPMAP), io_read(eio + EIO_NODEMAP),
	    (unsigned long long)pic_read_bitmap(PIC_MASK),
	    (unsigned long long)pic_read_bitmap(PIC_HTMSI_ENABLE));
	if (intc_diag_round == 1) {
		for (unsigned int irq = 0; irq < wired_count; irq++) {
			if (!(enabled[irq / 32] & (1U << (irq % 32))))
				continue;
			printf("IRQ_DIAG gsi=%u route=%02x vector=%02x\n", irq + gsi_base,
			    bus_space_read_1(&loongarch64_bs_tag, pic, 0x100 + irq),
			    bus_space_read_1(&loongarch64_bs_tag, pic, PIC_VECTOR + irq));
		}
	}
	if (intc_probe_cookie)
		printf("IRQ_PROBE round=%u vector=%u source=%s sent=%u hits=%u\n",
		    intc_diag_round, intc_probe_vector,
		    intc_probe_virtual ? "virtual-msi" : "iocsr-1140",
		    intc_probe_sent, intc_probe_hits);
	if (intc_diag_round == 1)
		intc_probe_send();
	if (intc_diag_round < 3)
		timeout_add_sec(&intc_diag_timer, 20);
}
#endif

/* Serialize software and hardware enable masks together. Mask level sources
 * at the bridge while servicing them, leaving the EIO message receiver enabled.
 * The bridge's HT-message latch needs CLEAR before each masked-to-unmasked
 * transition, even for level sources. Do not clear other established sources:
 * sharing a handler or changing a neighbour must not discard their requests.
 */
static void
update_enable(unsigned int bank)
{
	if (bank * 32 < wired_count) {
		uint32_t mask = bank * 32 + 32 <= wired_count ? ~0U :
		    (1U << (wired_count % 32)) - 1;
		uint32_t unmask = enabled[bank] & mask & ~wired_active[bank];
		uint32_t newly = unmask & ~wired_unmasked[bank];

		/* Close retiring/active sources before changing the receiver. */
		bus_space_write_4(&loongarch64_bs_tag, pic, PIC_MASK + bank * 4,
		    ~(wired_unmasked[bank] & unmask));
		if (newly)
			bus_space_write_4(&loongarch64_bs_tag, pic,
			    PIC_CLEAR + bank * 4, newly);
		io_write(eio + EIO_ENABLE + bank * 4, enabled[bank]);
		bus_space_write_4(&loongarch64_bs_tag, pic, PIC_MASK + bank * 4,
		    ~unmask);
		wired_unmasked[bank] = unmask;
	} else
		io_write(eio + EIO_ENABLE + bank * 4, enabled[bank]);
}

static void
external_dispatch(void *arg, struct trapframe *tf)
{
	unsigned int bank, irq, i;
	unsigned long state;
	int oldipl;

	KASSERT(curcpu()->ci_hwid == target_cpu);
#if defined(RAMDISK_HOOKS) && defined(LOONGARCH_IRQ_DIAGNOSTIC)
	intc_diag_dispatches++;
#endif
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
			if (irq < wired_count && !(wired_edges & (1ULL << irq))) {
				wired_active[bank] |= bit;
				update_enable(bank);
			}
			/* Ack the received message before callbacks. A later message
			 * must survive until the next dispatch, including wired IRQs. */
			io_write(eio + EIO_COREISR + bank * 4, bit);
			if (irq < wired_count && (wired_edges & (1ULL << irq))) {
				/* Rearm the bridge after acknowledging EIO. Leave
				 * edges enabled to retain a new edge during callbacks. */
				bus_space_write_4(&loongarch64_bs_tag, pic,
				    PIC_CLEAR + bank * 4, bit);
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
#if defined(RAMDISK_HOOKS) && defined(LOONGARCH_IRQ_DIAGNOSTIC)
				intc_diag_calls[bank]++;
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
			if (irq < wired_count && !(wired_edges & (1ULL << irq))) {
				state = intc_lock();
				wired_active[bank] &= ~bit;
				/* Replay an asserted source only if a handler still exists. */
				update_enable(bank);
				intc_unlock(state);
			}
		}
	}
}

static void
intc_init(bus_addr_t pic_pa, unsigned long eio_base, unsigned int input,
    int acpi)
{
	unsigned long state = intr_disable(), misc;
	unsigned int i, route;

	KASSERT(!initialized);
	target_cpu = curcpu()->ci_hwid;
	if (target_cpu >= 4 || input < 2 || input > 5)
		panic("intc: unsupported EIO boot CPU or cascade");
#ifdef MULTIPROCESSOR
	mtx_init(&handler_lock, IPL_HIGH);
#endif
	if (bus_space_map(&loongarch64_bs_tag, pic_pa, 0x400, 0, &pic))
		panic("intc: cannot map PIC");
	eio = eio_base;
	if (acpi) {
		uint32_t version = bus_space_read_4(&loongarch64_bs_tag, pic, 4);
		wired_count = ((version >> 16) & 255) + 1;
		if ((version & 255) != 1 || wired_count > 64 || wired_count > msi_first)
			panic("intc: unsupported BIO identification %x", version);
	}
	pic_write_bitmap(PIC_MASK, ~0ULL);
	pic_write_bitmap(PIC_EDGE, 0);
	pic_write_bitmap(PIC_POLARITY, 0);
	pic_write_bitmap(PIC_CLEAR, ~0ULL);
	for (i = 0; i < 8; i++) {
		io_write(eio + EIO_ENABLE + i * 4, 0);
		io_write(eio + EIO_COREISR + i * 4, ~0U);
	}
	/* Preserve firmware's pin encoding mode (IOCSR MISC bit 49). */
	__asm__ volatile("iocsrrd.d %0, %1" : "=r"(misc) : "r"(0x420UL));
	route = (misc & (1UL << 49)) ? input - 2 : 1U << (input - 2);
	route *= 0x01010101U;
	io_write(eio + EIO_IPMAP, route);
	io_write(eio + EIO_IPMAP + 4, route);
	for (i = 0; i < wired_count; i++)
		bus_space_write_1(&loongarch64_bs_tag, pic, PIC_VECTOR + i, i);
	for (i = 0; i < 64; i++)
		io_write(eio + EIO_COREMAP + i * 4, (1U << target_cpu) * 0x01010101U);
	__asm__ volatile("iocsrrd.d %0, %1" : "=r"(misc) : "r"(0x420UL));
	if (acpi) {
		/* Physical EIO routing uses an enabled BOUNCE bitmap. COREMAP
		 * still selects the boot CPU, and individual sources remain
		 * masked by EIO_ENABLE until established. */
		/* Each 16-bit node-map entry is a destination-node bitmap.
		 * Initialize the full identity map, not only node zero. */
		for (i = 0; i < 16; i += 2)
			io_write(eio + EIO_NODEMAP + i * 2,
			    (1U << i) | (1U << (i + 17)));
		for (i = 0; i < 8; i++)
			io_write(eio + EIO_BOUNCE + i * 4, ~0U);
		/* Select fixed HT0-low routing while all bridge inputs are
		 * masked; do not inherit firmware's rotating/idle policy. */
		for (i = 0; i < wired_count; i++)
			bus_space_write_1(&loongarch64_bs_tag, pic, PIC_ROUTE + i, 1);
		pic_write_bitmap(PIC_AUTO0, 0);
		pic_write_bitmap(PIC_AUTO1, 0);
		pic_write_bitmap(PIC_HTMSI_ENABLE,
		    wired_count == 64 ? ~0ULL : (1ULL << wired_count) - 1);
	}
	misc |= 1UL << 48;
	__asm__ volatile("iocsrwr.d %0, %1" :: "r"(misc), "r"(0x420UL) : "memory");
	loongarch_cpu_intr_establish(input, IPL_BIO, external_dispatch, NULL);
	initialized = 1;
#if defined(RAMDISK_HOOKS) && defined(LOONGARCH_IRQ_DIAGNOSTIC)
	if (acpi) {
		intc_probe_init();
		timeout_set(&intc_diag_timer, intc_diag, NULL);
		timeout_add_sec(&intc_diag_timer, 20);
	}
#endif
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
		loongarch_iocsr_write32(target_cpu, eio + EIO_COREISR + (irq / 32) * 4,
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

void
loongarch_intc_init(bus_addr_t pic_pa, unsigned long eio_base)
{
	intc_init(pic_pa, eio_base, CPU_INPUT, 0);
}

void
loongarch_intc_init_acpi(const struct la_acpi_topology *topology)
{
	const struct la_acpi_controller *picinfo = NULL, *eioinfo = NULL;
	const struct la_acpi_controller *msi = NULL, *c;
	unsigned int i;
	for (i = 0; i < topology->ncontrollers; i++) {
		c = &topology->controllers[i];
		switch (c->type) {
		case 20:
			if (eioinfo) panic("intc: multiple EIO controllers unsupported");
			eioinfo = c;
			break;
		case 21:
			if (msi) panic("intc: multiple MSI controllers unsupported");
			msi = c;
			break;
		case 22:
			if (picinfo) panic("intc: multiple BIO controllers unsupported");
			picinfo = c;
			break;
		}
	}
	if (!picinfo || !eioinfo || !msi || eioinfo->node != 0 ||
	    (eioinfo->node_map && !(eioinfo->node_map & 1)) ||
	    msi->start < 32 || msi->start >= 256 || msi->count > 256 - msi->start ||
	    !msi->address || msi->address >= (1ULL << 48))
		panic("intc: unsupported ACPI interrupt topology");
	gsi_base = picinfo->gsi_base;
	msi_first = msi->start;
	msi_count = msi->count;
	loongarch_msi_address = msi->address;
	/* Version-1 BIO describes the LS7A register layout. Some firmware
	 * reports an undersized aperture; verify its hardware version/count
	 * before programming the documented 0x400-byte register interface. */
	if (picinfo->size < 0x400)
		printf("intc: MADT BIO size %u, checking version-1 register aperture\n",
		    picinfo->size);
	intc_init(picinfo->address, 0x1400, eioinfo->cascade[0], 1);
	printf("external interrupts: BIO GSI %u..%u, MSI %u..%u, CPU %u\n",
	    gsi_base, gsi_base + wired_count - 1, msi_first,
	    msi_first + msi_count - 1, target_cpu);
}

void *
loongarch_intc_establish_gsi(unsigned int gsi, int edge, int low, int level,
    int (*fn)(void *), void *arg)
{
	struct external_handler *ih;
	unsigned int irq, i;
	unsigned long state;
	uint64_t bit;
	int flags = level & IPL_MPSAFE;
	level &= IPL_IRQMASK;
	if (!initialized || gsi < gsi_base || gsi - gsi_base >= wired_count ||
	    !fn || level < IPL_BIO || level > IPL_HIGH)
		return NULL;
	irq = gsi - gsi_base;
	bit = 1ULL << irq;
	state = intc_lock();
	for (i = 0; i < 4; i++) {
		if ((handlers[irq][i].func || handlers[irq][i].retiring) &&
		    (!!(wired_edges & bit) != edge || !!(wired_polarity & bit) != low)) {
			intc_unlock(state);
			return NULL;
		}
	}
	ih = handler_reserve(irq, level, flags, fn, arg);
	if (ih) {
		wired_edges = (wired_edges & ~bit) | (edge ? bit : 0);
		wired_polarity = (wired_polarity & ~bit) | (low ? bit : 0);
		pic_write_bitmap(PIC_EDGE, wired_edges);
		pic_write_bitmap(PIC_POLARITY, wired_polarity);
		enabled[irq / 32] |= 1U << (irq % 32);
		update_enable(irq / 32);
	}
	intc_unlock(state);
	return ih;
}

void *
loongarch_intc_msi_establish(int level, int (*fn)(void *), void *arg,
    unsigned int *vector)
{
	struct external_handler *ih = NULL;
	unsigned int irq;
	unsigned long state;
	int flags = level & IPL_MPSAFE;
	level &= IPL_IRQMASK;
	if (!initialized || !fn || level < IPL_BIO || level > IPL_HIGH)
		return NULL;
	state = intc_lock();
	for (irq = msi_first; irq < msi_first + msi_count; irq++) {
		ih = handler_reserve(irq, level, flags, fn, arg);
		if (ih) {
			*vector = irq;
			enabled[irq / 32] |= 1U << (irq % 32);
			update_enable(irq / 32);
			break;
		}
	}
	intc_unlock(state);
	return ih;
}
