/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_IPI_H_
#define _MACHINE_IPI_H_

struct trapframe;
struct cpu_info;
#define LOONGARCH_IPI_WAKE (1U << 9)
#define LOONGARCH_IPI_DDB (1U << 10)
/* Publish scheduler work before waking an initialized remote CPU. */
void loongarch_cpu_wake(struct cpu_info *);
/* Initialize on the receiving CPU. Bit 0 is reserved for firmware startup.
 * Reasons coalesce: callers must publish work before sending and drain all
 * published work in the callback. This interface is not a counted queue.
 */
void loongarch_ipi_init(unsigned int,
    void (*)(void *, unsigned int, struct trapframe *), void *);
void loongarch_ipi_send(unsigned int, unsigned int);
/* Full-word IOCSR write to a physical CPU, ordered before subsequent work.
 * Address must be word-aligned and fit the ANY_SEND 16-bit address field.
 */
void loongarch_iocsr_write32(unsigned int, unsigned int, unsigned int);
/* One attempt at the QEMU direct-boot ROM mailbox protocol. The caller
 * supplies a stable entry address and retries until shared startup state
 * acknowledges entry. This does not initialize MMU, stack or cpu_info.
 */
void loongarch_ipi_boot(unsigned int, unsigned long);
void loongarch_ipi_boot_arg(unsigned int, unsigned long, unsigned long);

#endif
