/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Loongson IOCSR IPI controller used by QEMU virt. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/cpu.h>
#include <machine/ipi.h>

/* Physical entry reads this table PC-relatively before using a stack.
 * Firmware may clear argument mailboxes before jumping to mailbox 0.
 */
volatile unsigned long loongarch_secondary_records[1024];

#define IPI_STATUS 0x1000
#define IPI_ENABLE 0x1004
#define IPI_CLEAR  0x100c
#define IPI_SEND   0x1040
#define IPI_MAIL_SEND 0x1048
#define IPI_ANY_SEND  0x1158

static unsigned int
ipi_read(unsigned int reg)
{
	unsigned int value;
	__asm__ volatile("iocsrrd.w %0, %1" : "=r"(value) : "r"(reg) : "memory");
	return value;
}

static void
ipi_write(unsigned int reg, unsigned int value)
{
	__asm__ volatile("iocsrwr.w %0, %1" :: "r"(value), "r"(reg) : "memory");
}

static void
ipi_write64(unsigned int reg, unsigned long value)
{
	__asm__ volatile("iocsrwr.d %0, %1" :: "r"(value), "r"(reg) : "memory");
}

void
loongarch_iocsr_write32(unsigned int cpuid, unsigned int reg, unsigned int value)
{
	if (cpuid >= 1024 || reg > 0xffff || (reg & 3))
		panic("iocsr_write32: invalid CPU or register");
	/* Byte-preserve mask bits 27-30 are zero: replace the complete word.
	 * Bit 31 requests completion before the sender proceeds.
	 */
	__asm__ volatile("dbar 0" ::: "memory");
	ipi_write64(IPI_ANY_SEND, (unsigned long)value << 32 |
	    0x80000000UL | (unsigned long)cpuid << 16 | reg);
	__asm__ volatile("dbar 0" ::: "memory");
}

void
loongarch_ipi_boot(unsigned int cpuid, unsigned long entry)
{
	unsigned long target = (unsigned long)cpuid << 16;

	if (cpuid >= 1024 || entry == 0 || (entry & 3))
		panic("ipi_boot: invalid CPU or entry");
	/* ROM polls the low mailbox word. Publish the high half first. */
	ipi_write64(IPI_MAIL_SEND,
	    (entry & 0xffffffff00000000UL) | 0x80000004UL | target);
	ipi_write64(IPI_MAIL_SEND, (entry << 32) | 0x80000000UL | target);
	__asm__ volatile("dbar 0" ::: "memory");
	/* A retry must create a fresh transition if the earlier startup bit
	 * stayed pending while the ROM entered IDLE. Only clear bit 0;
	 * other reasons can belong to a CPU that has just acknowledged entry.
	 */
	loongarch_iocsr_write32(cpuid, IPI_CLEAR, 1);
	loongarch_ipi_send(cpuid, 1);
}

void
loongarch_ipi_boot_arg(unsigned int cpuid, unsigned long entry,
    unsigned long record)
{
	if (cpuid >= 1024 || entry == 0 || (entry & 3) ||
	    record == 0 || (record & 7))
		panic("ipi_boot_arg: invalid startup record");
	loongarch_secondary_records[cpuid] = record;
	__asm__ volatile("dbar 0" ::: "memory");
	loongarch_ipi_boot(cpuid, entry);
}

static void
ipi_intr(void *arg, struct trapframe *tf)
{
	struct cpu_info *ci = arg;
	unsigned int pending;

	KASSERT(ci == curcpu());
	pending = ipi_read(IPI_STATUS);
	/* Clear before dispatch so a new request during the callback remains
	 * pending. Also consume a late firmware startup retry on bit 0.
	 */
	ipi_write(IPI_CLEAR, pending);
	__asm__ volatile("dbar 0" ::: "memory");
	pending &= ci->ci_ipi_mask;
	if (pending)
		ci->ci_ipi_handler(ci->ci_ipi_arg, pending, tf);
}

void
loongarch_ipi_init(unsigned int mask,
    void (*handler)(void *, unsigned int, struct trapframe *), void *arg)
{
	struct cpu_info *ci = curcpu();
	unsigned long state;

	if (mask == 0 || (mask & 1) || handler == NULL || ci->ci_ipi_handler)
		panic("ipi_init: invalid or duplicate registration");
	state = intr_disable();
	ci->ci_ipi_mask = mask;
	ci->ci_ipi_handler = handler;
	ci->ci_ipi_arg = arg;
	ipi_write(IPI_CLEAR, ~0U);
	ipi_write(IPI_ENABLE, mask);
	loongarch_cpu_intr_establish(12, IPL_IPI, ipi_intr, ci);
	intr_restore(state);
}

void
loongarch_ipi_send(unsigned int cpuid, unsigned int reasons)
{
	unsigned int bit;

	if (cpuid >= 1024 || reasons == 0)
		panic("ipi_send: invalid CPU or empty reasons");
	/* Publish shared work before the target observes the interrupt. */
	__asm__ volatile("dbar 0" ::: "memory");
	for (bit = 0; bit < 32; bit++)
		if (reasons & (1U << bit))
			ipi_write(IPI_SEND, 0x80000000U | cpuid << 16 | bit);
}

void
loongarch_cpu_wake(struct cpu_info *ci)
{
	if (ci == curcpu())
		return;
	KASSERT(ci->ci_ipi_handler != NULL);
	KASSERT(ci->ci_ipi_mask & LOONGARCH_IPI_WAKE);
	loongarch_ipi_send(ci->ci_hwid, LOONGARCH_IPI_WAKE);
}
