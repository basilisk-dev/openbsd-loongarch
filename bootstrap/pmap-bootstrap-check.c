/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>
#include <machine/pte.h>
#include <machine/tlb.h>

/* The test RAM extent is deliberately contiguous and separate from the real
 * probe image. Firmware discovery and UVM registration are not simulated. */
static struct {
    unsigned char image[3][PAGE_SIZE];
    unsigned char arena[16][PAGE_SIZE];
} fixture __aligned(PAGE_SIZE);
extern unsigned char probe_mmu_code[], probe_mmu_code_end[];
extern volatile unsigned long probe_mmu_faults;

int
probe_pmap_bootstrap(void)
{
    struct pmap saved = *pmap_kernel();
    vaddr_t saved_max = pmap_maxkvaddr;
    unsigned long saved_root = csr_read(LA_CSR_PGDH);
    unsigned long faults = probe_mmu_faults;
    struct pmap_bootstrap_info bi;
    vaddr_t first, last;
    paddr_t next, extracted;
    uint64_t value = 0x12345678, output;
    pt_entry_t text, rodata, data;
    int ok = 1;

    memset(&fixture, 0xa5, sizeof(fixture));
    memcpy(fixture.image[0], probe_mmu_code, probe_mmu_code_end - probe_mmu_code);
    memcpy(fixture.image[1], &value, sizeof(value));
    bi.kernel_start = (paddr_t)fixture.image;
    bi.text_end = bi.kernel_start + PAGE_SIZE;
    bi.rodata_end = bi.text_end + PAGE_SIZE;
    bi.kernel_end = bi.rodata_end + PAGE_SIZE;
    bi.table_start = (paddr_t)fixture.arena;
    bi.table_end = bi.table_start + sizeof(fixture.arena);
    pmap_kernel()->pm_root = NULL;
    pmap_kernel()->pm_rootpa = 0;
    pmap_kernel()->pm_stats.resident_count = 0;
    pmap_kernel()->pm_stats.wired_count = 0;
    next = pmap_bootstrap(&bi);
    /* Root, two intermediate directories and ten 2 MiB leaf tables. */
    ok &= next == bi.table_start + 13 * PAGE_SIZE;
    ok &= csr_read(LA_CSR_PGDH) == bi.table_start;
    ok &= pmap_kernel()->pm_rootpa == bi.table_start;
    ok &= pmap_maxkvaddr == VM_MIN_KERNEL_ADDRESS + (20UL << 20);
    pmap_virtual_space(&first, &last);
    ok &= first == KERNBASE + 3 * PAGE_SIZE && last == VM_MAX_KERNEL_ADDRESS;
    ok &= pmap_resident_count(pmap_kernel()) == 3;
    ok &= pmap_wired_count(pmap_kernel()) == 3;
    for (int i = 0; i < 3; i++) {
        ok &= pmap_extract_locked(pmap_kernel(), KERNBASE + i * PAGE_SIZE + 37,
            &extracted);
        ok &= extracted == bi.kernel_start + i * PAGE_SIZE + 37;
    }
    ok &= !pmap_extract_locked(pmap_kernel(), first, NULL);
    text = *pmap_pte_lookup(pmap_kernel(), KERNBASE);
    rodata = *pmap_pte_lookup(pmap_kernel(), KERNBASE + PAGE_SIZE);
    data = *pmap_pte_lookup(pmap_kernel(), KERNBASE + 2 * PAGE_SIZE);
    ok &= (text & (LA_PTE_EXEC | LA_PTE_NX | LA_PTE_D | LA_PTE_WRITE)) == LA_PTE_EXEC;
    ok &= (rodata & (LA_PTE_NX | LA_PTE_D | LA_PTE_WRITE)) == LA_PTE_NX;
    ok &= (data & (LA_PTE_NX | LA_PTE_D | LA_PTE_WRITE)) ==
        (LA_PTE_NX | LA_PTE_D | LA_PTE_WRITE);
    ok &= ((int (*)(void))KERNBASE)() == 42;
    ok &= kcopy((void *)(KERNBASE + PAGE_SIZE), &output, sizeof(output)) == 0;
    ok &= output == value;
    ok &= kcopy(&value, (void *)(KERNBASE + 2 * PAGE_SIZE), sizeof(value)) == 0;
    ok &= kcopy((void *)(KERNBASE + 2 * PAGE_SIZE), &output, sizeof(output)) == 0;
    ok &= output == value;
    ok &= kcopy(&value, (void *)KERNBASE, sizeof(value)) == EFAULT;
    ok &= kcopy(&value, (void *)(KERNBASE + PAGE_SIZE), sizeof(value)) == EFAULT;
    ok &= probe_mmu_faults == faults + 2;
    for (paddr_t pa = next; pa < bi.table_end; pa++)
        ok &= *(unsigned char *)PHYS_TO_DMAP(pa) == 0xa5;
    *pmap_kernel() = saved;
    pmap_maxkvaddr = saved_max;
    csr_write(LA_CSR_PGDH, saved_root);
    loongarch_tlb_flush_all();
    return ok;
}
