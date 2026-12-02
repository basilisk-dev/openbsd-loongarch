/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_TLB_H_
#define _MACHINE_TLB_H_

/* Local CPU operations. Remote shootdowns must be performed by pmap/IPIs. */
static __inline void
loongarch_tlb_flush_all(void)
{
    __asm__ volatile("dbar 0; invtlb 0, $zero, $zero; ibar 0" ::: "memory");
}

static __inline void
loongarch_tlb_flush_asid(unsigned int asid)
{
    __asm__ volatile("dbar 0; invtlb 4, %0, $zero; ibar 0" ::
        "r"((unsigned long)(asid & 0x3ff)) : "memory");
}

static __inline void
loongarch_tlb_flush_page(unsigned int asid, unsigned long va)
{
    /* Includes global entries for this VA as required for kernel mappings. */
    __asm__ volatile("dbar 0; invtlb 6, %0, %1; ibar 0" ::
        "r"((unsigned long)(asid & 0x3ff)), "r"(va) : "memory");
}

void loongarch_tlb_refill(void);
struct cpu_info;
#define LOONGARCH_IPI_TLB (1U << 6)
/* Caller retains a stable list of online CPUs, publishing page-table changes
 * before calling. Targets must service IPI_TLB with loongarch_tlb_service().
 * Callers waiting for a concurrent request service their own pending flush,
 * allowing this primitive to operate with local interrupts disabled.
 * This does not provide pmap mutation locking or CPU/pmap lifetime tracking.
 */
void loongarch_tlb_service(void);
void loongarch_tlb_shootdown(struct cpu_info **, unsigned int);
#endif
