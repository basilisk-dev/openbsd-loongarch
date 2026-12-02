/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <uvm/uvm_extern.h>
#include <machine/pcb.h>
#include <machine/pte.h>
#include <machine/tlb.h>

extern int probe_fpu(void);
extern int probe_switch(void);
extern int probe_fork(void);
extern int probe_exec(void);
extern int probe_syscall_result(void);
extern int probe_intr(void);
extern int probe_cpu_intr(void);
extern int probe_intc(void);
extern int probe_pmap_protect(vaddr_t, paddr_t);
extern int probe_signal_context(void);
extern int probe_pmap_bootstrap(void);
extern int probe_bus_space(void);
extern int probe_dma_sync(void);
extern int probe_console(void);
extern int probe_checksums(void);
#define USER_VA 0x40000000UL
static pt_entry_t user_tables[2][4][LA_PT_ENTRIES] __aligned(4096);
static unsigned char user_code_page[PAGE_SIZE] __aligned(4096);
static struct pmap switch_pmaps[2];
static struct vmspace switch_vmspaces[2];
static struct proc switch_procs[2];
volatile unsigned long probe_mapped_active, probe_mapped_code;
unsigned long probe_mapped_kernel_sp;
extern unsigned char probe_user_load_code[], probe_user_load_end[];
extern unsigned char probe_user_value_code[], probe_user_value_end[];
extern unsigned long probe_mapped_user(unsigned long, unsigned long);

#define TEST_VA 0xffff800000400000UL
#define RW (LA_PTE_READ | LA_PTE_WRITE | LA_PTE_PRESENT | LA_PTE_V | LA_PTE_D | LA_PTE_MAT_CC | LA_PTE_NX)
static uint64_t tables[4][LA_PT_ENTRIES] __aligned(4096);
static unsigned char pages[2][4096] __aligned(4096);
static struct vm_page page_descriptors[2];
static pt_entry_t growth_root[LA_PT_ENTRIES] __aligned(4096);
static pt_entry_t growth_pages[5][LA_PT_ENTRIES] __aligned(4096);
static unsigned int release_count;
static paddr_t released[5];
static void
probe_release_table(paddr_t pa, void *arg)
{
    (void)arg;
    if (release_count >= 5)
        panic("too many page-table releases");
    for (unsigned int i = 0; i < release_count; i++)
        if (released[i] == pa)
            panic("duplicate page-table release");
    released[release_count++] = pa;
    memset((void *)PHYS_TO_DMAP(pa), 0xa5, PAGE_SIZE);
}

struct growth_allocator { unsigned int used, limit; };

static int
probe_alloc_table(void *arg, paddr_t *pa)
{
    struct growth_allocator *alloc = arg;
    if (alloc->used == alloc->limit)
        return 0;
    *pa = (paddr_t)growth_pages[alloc->used++];
    return 1;
}

/* Unpublished test pmaps: no concurrent mutators or mutex operations. */
struct pmap kernel_pmap_;
static struct pmap user_pmap;
static struct pcb mmu_pcb;
struct cpu_info probe_mmu_cpu = { .ci_curpcb = &mmu_pcb };
volatile unsigned long probe_mmu_active, probe_mmu_faults, probe_mmu_nx;
volatile unsigned long probe_mmu_expect_nx;
extern unsigned char probe_mmu_code[], probe_mmu_code_end[];

static int
read_value(unsigned long address, uint64_t expected)
{
    uint64_t value = 0;
    return kcopy((void *)address, &value, sizeof(value)) == 0 && value == expected;
}

/* A TLB entry may be evicted without guest invalidation, including when KVM
 * moves this vCPU to another host CPU. Before invalidation either translation
 * is legal; after invalidation callers still require the new value exactly.
 */
static int
read_unflushed_value(unsigned long address, uint64_t cached, uint64_t current)
{
    uint64_t value = 0;
#ifdef PROBE_TLB_EVICT
    /* Fault injection: exercise the permitted early-eviction case. */
    loongarch_tlb_flush_all();
#endif
    return kcopy((void *)address, &value, sizeof(value)) == 0 &&
        (value == cached || value == current);
}

int
probe_mmu_body(void)
{
    unsigned long mode = csr_read(LA_CSR_CRMD);
    unsigned long window = csr_read(LA_CSR_DMW0);
    unsigned long ram_window = csr_read(LA_CSR_DMW1);
    unsigned long low = csr_read(LA_CSR_PGDL), high = csr_read(LA_CSR_PGDH);
    unsigned long entry = csr_read(LA_CSR_TLBRENTRY);
    unsigned long asid = csr_read(LA_CSR_ASID), ps = csr_read(LA_CSR_STLBPS);
    uint64_t pa0 = (uint64_t)pages[0], pa1 = (uint64_t)pages[1];
    uint64_t value = 999;
    paddr_t extracted;
    int ok;
    unsigned int indices[3];
    for (unsigned int i = 0; i < 3; i++) {
        indices[i] = LA_PT_INDEX(TEST_VA, 3 - i);
        tables[i][indices[i]] = (uint64_t)tables[i + 1];
    }
    *(uint64_t *)(pages[0] + 128) = 111;
    *(uint64_t *)(pages[1] + 128) = 222;
    for (unsigned int i = 0; i < (unsigned long)(probe_mmu_code_end - probe_mmu_code); i++)
        pages[0][i] = probe_mmu_code[i];
    tables[3][0] = pa0 | RW;
    tables[3][1] = pa1 | RW;
    csr_write(LA_CSR_PGDL, 0);
    csr_write(LA_CSR_PGDH, (uint64_t)tables[0]);
    csr_write(LA_CSR_STLBPS, 12);
    csr_write(LA_CSR_ASID, 1);
    csr_write(LA_CSR_TLBRENTRY, (unsigned long)loongarch_tlb_refill);
    csr_write(LA_CSR_DMW0, 0x11);
    csr_write(LA_CSR_DMW1, DMAP_MIN_ADDRESS | 0x11);
    loongarch_tlb_flush_all();
    probe_mmu_active = 1;
    csr_write(LA_CSR_CRMD, (mode & ~(LA_CRMD_DA | LA_CRMD_IE)) |
        LA_CRMD_PG | 0xa0);

    ok = probe_fpu();
    if (!ok)
        panic("FP/vector context probe");
    ok &= read_value(TEST_VA + 128, 111) && read_value(TEST_VA + 4096 + 128, 222);
    kernel_pmap_.pm_root = tables[0];
    user_pmap.pm_root = tables[0];
    extracted = 0;
    ok &= pmap_extract_locked(pmap_kernel(), TEST_VA + 123, &extracted);
    ok &= extracted == pa0 + 123;
    ok &= pmap_extract_locked(pmap_kernel(), TEST_VA + PAGE_SIZE + 37, &extracted);
    ok &= extracted == pa1 + 37;
    ok &= pmap_extract_locked(pmap_kernel(), TEST_VA, NULL);
    ok &= pmap_extract_locked(pmap_kernel(), PHYS_TO_DMAP(pa0) + 19, &extracted);
    ok &= extracted == pa0 + 19;
    ok &= !pmap_extract_locked(&user_pmap, PHYS_TO_DMAP(pa0), NULL);
    ok &= !pmap_extract_locked(&user_pmap, TEST_VA, NULL);
    ok &= !pmap_extract_locked(pmap_kernel(), 0x800000400000UL, NULL);
    tables[0][0] = tables[0][indices[0]];
    ok &= pmap_extract_locked(&user_pmap, 0x400000 + 57, &extracted);
    ok &= extracted == pa0 + 57;
    tables[0][0] = 0;
    /* A present mapping can target physical page zero with V cleared. */
    tables[3][0] = LA_PTE_PRESENT;
    ok &= pmap_extract_locked(pmap_kernel(), TEST_VA + 71, &extracted);
    ok &= extracted == 71;
    tables[3][0] = 0;
    extracted = 0x12345678;
    ok &= !pmap_extract_locked(pmap_kernel(), TEST_VA, &extracted);
    ok &= extracted == 0x12345678;
    tables[3][0] = pa0 | RW;
    ok &= kcopy(&value, (void *)(TEST_VA + 128), 8) == 0;
    ok &= *(volatile uint64_t *)(pages[0] + 128) == 999;
    tables[3][0] = pa1 | RW;
    ok &= read_unflushed_value(TEST_VA + 128, 999, 222);
    loongarch_tlb_flush_page(1, TEST_VA);
    ok &= read_value(TEST_VA + 128, 222);

    tables[3][0] = pa0 | RW;
    csr_write(LA_CSR_ASID, 2);
    ok &= read_value(TEST_VA + 128, 999);
    csr_write(LA_CSR_ASID, 1);
    ok &= read_unflushed_value(TEST_VA + 128, 222, 999);
    loongarch_tlb_flush_asid(1);
    ok &= read_value(TEST_VA + 128, 999);

    tables[3][0] = pa1 | RW | LA_PTE_G;
    tables[3][1] = pa1 | RW | LA_PTE_G;
    loongarch_tlb_flush_all();
    ok &= read_value(TEST_VA + 128, 222);
    tables[3][0] = pa0 | RW | LA_PTE_G;
    csr_write(LA_CSR_ASID, 2);
    loongarch_tlb_flush_asid(2); /* Global entries may still be evicted. */
    ok &= read_unflushed_value(TEST_VA + 128, 222, 999);
    loongarch_tlb_flush_page(2, TEST_VA);
    ok &= read_value(TEST_VA + 128, 999);

    tables[3][0] = pa0 | (RW & ~LA_PTE_D);
    loongarch_tlb_flush_all();
    ok &= kcopy(&value, (void *)(TEST_VA + 128), 8) == EFAULT;
    tables[3][0] = pa0 | RW | LA_PTE_NR;
    loongarch_tlb_flush_all();
    ok &= kcopy((void *)(TEST_VA + 128), &value, 8) == EFAULT;
    tables[3][0] = pa0 | (RW & ~LA_PTE_V);
    loongarch_tlb_flush_all();
    ok &= kcopy((void *)(TEST_VA + 128), &value, 8) == EFAULT;
    tables[3][0] = pa0 | RW;

    for (unsigned int i = 0; i < 3; i++) {
        uint64_t saved = tables[i][indices[i]];
        tables[i][indices[i]] = 0;
        ok &= !pmap_extract_locked(pmap_kernel(), TEST_VA, NULL);
        loongarch_tlb_flush_all();
        ok &= kcopy((void *)(TEST_VA + 128), &value, 8) == EFAULT;
        tables[i][indices[i]] = saved;
    }
    kernel_pmap_.pm_root = NULL;
    ok &= !pmap_extract_locked(pmap_kernel(), TEST_VA, NULL);
    kernel_pmap_.pm_root = tables[0];
    csr_write(LA_CSR_PGDH, 0);
    loongarch_tlb_flush_all();
    ok &= kcopy((void *)(TEST_VA + 128), &value, 8) == EFAULT;
    csr_write(LA_CSR_PGDH, (uint64_t)tables[0]);

    tables[3][0] = pa0 | (RW & ~LA_PTE_NX);
    loongarch_tlb_flush_all();
    ok &= ((int (*)(void))TEST_VA)() == 42;
    tables[3][0] |= LA_PTE_NX;
    loongarch_tlb_flush_all();
    probe_mmu_expect_nx = 1;
    ok &= ((int (*)(void))TEST_VA)() == -1;
    probe_mmu_expect_nx = 0;

    /* Use the actual kernel mapping API on two initially empty leaves. */
    {
        vaddr_t kva = TEST_VA + 2 * PAGE_SIZE;
        ok &= kcopy((void *)(kva + 128), &value, 8) == EFAULT;
        pmap_kenter_pa(kva, pa0, PROT_READ | PROT_WRITE);
        ok &= kernel_pmap_.pm_stats.resident_count == 1;
        ok &= kernel_pmap_.pm_stats.wired_count == 1;
        ok &= tables[3][3] == LA_PTE_G;
        ok &= read_value(kva + 128, 999);
        pmap_kenter_pa(kva, pa1, PROT_READ);
        ok &= read_value(kva + 128, 222); /* replacement invalidates old TLB */
        ok &= kernel_pmap_.pm_stats.resident_count == 1;
        ok &= kcopy(&value, (void *)(kva + 128), 8) == EFAULT;
        pmap_kenter_pa(kva + PAGE_SIZE, pa0, PROT_READ | PROT_WRITE);
        ok &= read_value(kva + PAGE_SIZE + 128, 999);
        pmap_kremove(kva, PAGE_SIZE);
        ok &= tables[3][2] == LA_PTE_G;
        ok &= kcopy((void *)(kva + 128), &value, 8) == EFAULT;
        ok &= read_value(kva + PAGE_SIZE + 128, 999);
        ok &= kernel_pmap_.pm_stats.resident_count == 1;
        pmap_kenter_pa(kva, pa1 | PMAP_DEVICE, PROT_NONE);
        ok &= !(tables[3][2] & (LA_PTE_V | LA_PTE_D | LA_PTE_MAT_CC));
        ok &= pmap_extract_locked(pmap_kernel(), kva, &extracted);
        ok &= extracted == pa1;
        pmap_kremove(kva, 2 * PAGE_SIZE);
        pmap_kremove(kva, 2 * PAGE_SIZE); /* repeated removal changes no counts */
        pmap_update(pmap_kernel());
        ok &= kernel_pmap_.pm_stats.resident_count == 0;
        ok &= kernel_pmap_.pm_stats.wired_count == 0;
        ok &= !pmap_extract_locked(pmap_kernel(), kva, NULL);
    }

    /* Grow a fresh kernel root, injecting exhaustion midway through a path. */
    {
        struct growth_allocator alloc = { 0, 1 };
        vaddr_t base = VM_MIN_KERNEL_ADDRESS;
        kernel_pmap_.pm_root = growth_root;
        pmap_maxkvaddr = base;
        for (unsigned int i = 0; i < 5; i++)
            memset(growth_pages[i], 0xa5, PAGE_SIZE);
        ok &= pmap_growkernel_alloc(base + 1, probe_alloc_table, &alloc) == base;
        ok &= alloc.used == 1;
        ok &= pmap_pte_lookup(pmap_kernel(), base) == NULL;
        alloc.limit = 5;
        ok &= pmap_growkernel_alloc(base + 1, probe_alloc_table, &alloc) ==
            base + (1UL << 21);
        ok &= alloc.used == 3;
        ok &= *pmap_pte_lookup(pmap_kernel(), base) == LA_PTE_G;
        ok &= *pmap_pte_lookup(pmap_kernel(), base + (1UL << 21) - PAGE_SIZE)
            == LA_PTE_G;
        ok &= pmap_growkernel_alloc(base + (1UL << 21) + 1,
            probe_alloc_table, &alloc) == base + (2UL << 21);
        ok &= alloc.used == 4;
        ok &= pmap_growkernel_alloc(base + 1, probe_alloc_table, &alloc) ==
            base + (2UL << 21);
        ok &= alloc.used == 4;
        csr_write(LA_CSR_PGDH, (paddr_t)growth_root);
        pmap_kenter_pa(base + (1UL << 21), pa0, PROT_READ);
        ok &= read_value(base + (1UL << 21) + 128, 999);
        pmap_kremove(base + (1UL << 21), PAGE_SIZE);
        kernel_pmap_.pm_root = tables[0];
        csr_write(LA_CSR_PGDH, (paddr_t)tables[0]);
        loongarch_tlb_flush_all();
        {
            struct pmap retired = {0};
            retired.pm_root = growth_root;
            retired.pm_rootpa = (paddr_t)growth_root;
            pmap_release_tables(&retired, probe_release_table, NULL);
            ok &= release_count == 5;
            ok &= released[4] == (paddr_t)growth_root;
            ok &= retired.pm_root == NULL && retired.pm_rootpa == 0;
        }
    }

    /* Same user VA, distinct PGDL roots; execute actual PLV3 translations. */
    {
        memcpy(user_code_page, probe_user_load_code,
            probe_user_load_end - probe_user_load_code);
        for (unsigned int i = 0; i < 2; i++) {
            for (unsigned int level = 0; level < 3; level++)
                user_tables[i][level][LA_PT_INDEX(USER_VA, 3 - level)] =
                    (paddr_t)user_tables[i][level + 1];
            user_tables[i][3][0] = (paddr_t)user_code_page |
                LA_PTE_PRESENT | LA_PTE_V | LA_PTE_PLV3 | LA_PTE_MAT_CC;
            user_tables[i][3][1] = (paddr_t)pages[i] | RW | LA_PTE_PLV3;
            switch_pmaps[i].pm_root = user_tables[i][0];
            switch_pmaps[i].pm_rootpa = (paddr_t)user_tables[i][0];
            switch_vmspaces[i].vm_map.pmap = &switch_pmaps[i];
            switch_procs[i].p_vmspace = &switch_vmspaces[i];
        }
        probe_mapped_active = 1;
        for (unsigned int i = 0; i < 3; i++) {
            unsigned int n = i & 1;
            probe_mmu_cpu.ci_curproc = &switch_procs[n];
            pmap_activate(&switch_procs[n]);
            ok &= probe_mmu_cpu.ci_curpm == &switch_pmaps[n];
            ok &= csr_read(LA_CSR_PGDH) == (paddr_t)tables[0];
            ok &= probe_mapped_user(USER_VA, USER_VA + PAGE_SIZE) ==
                (n == 0 ? 999UL : 222UL);
            ok &= probe_mapped_code == LA_ECODE_SYS;
            /* Activating/deactivating a non-running child changes nothing. */
            pmap_activate(&switch_procs[n ^ 1]);
            pmap_deactivate(&switch_procs[n ^ 1]);
            ok &= csr_read(LA_CSR_PGDL) == switch_pmaps[n].pm_rootpa;
        }
        /* Replace already-executed PLV3 code through its kernel alias,
         * without changing page tables or switching address spaces. */
        memcpy(user_code_page, probe_user_value_code,
            probe_user_value_end - probe_user_value_code);
        pmap_proc_iflush(NULL, USER_VA, PAGE_SIZE);
        ok &= probe_mapped_user(USER_VA, USER_VA + PAGE_SIZE) == 73;
        ok &= probe_mapped_code == LA_ECODE_SYS;
        memcpy(user_code_page, probe_user_load_code,
            probe_user_load_end - probe_user_load_code);
        pmap_proc_iflush(NULL, USER_VA, PAGE_SIZE);
        ok &= probe_mapped_user(USER_VA, USER_VA + PAGE_SIZE) == 999;
        ok &= probe_mapped_user(USER_VA, TEST_VA) == ~0UL;
        ok &= probe_mapped_code == LA_ECODE_PPI;
        pmap_deactivate(&switch_procs[0]);
        ok &= csr_read(LA_CSR_PGDL) == 0;
        ok &= probe_mmu_cpu.ci_curpm == pmap_kernel();
        ok &= probe_mapped_user(USER_VA, USER_VA + PAGE_SIZE) == ~0UL;
        ok &= probe_mapped_code == LA_ECODE_PIF;
        probe_mapped_active = 0;
        probe_mmu_cpu.ci_curproc = NULL;
        probe_mmu_cpu.ci_curpm = NULL;
    }

    if (!probe_switch())
        panic("probe_switch");
    if (!probe_fork())
        panic("probe_fork");
    if (!probe_exec())
        panic("probe_exec");
    if (!probe_signal_context())
        panic("probe_signal_context");
    if (!probe_syscall_result())
        panic("probe_syscall_result");
    if (!probe_intr())
        panic("probe_intr");
    if (!probe_cpu_intr())
        panic("probe_cpu_intr");
    if (!probe_intc())
        panic("probe_intc");
    if (!probe_pmap_protect(TEST_VA + 4 * PAGE_SIZE, pa1))
        panic("probe_pmap_protect");
    if (!probe_pmap_bootstrap())
        panic("probe_pmap_bootstrap");
    if (!probe_bus_space())
        panic("probe_bus_space");
    if (!probe_dma_sync())
        panic("probe_dma_sync");
    if (!probe_console())
        panic("probe_console");
    if (!probe_checksums())
        panic("probe_checksums");

    /* Exercise UVM page primitives through the cached physical window. */
    page_descriptors[0].phys_addr = pa0;
    page_descriptors[1].phys_addr = pa1;
    for (unsigned int i = 0; i < PAGE_SIZE; i++) {
        pages[0][i] = (unsigned char)(i ^ (i >> 8));
        pages[1][i] = 0xa5;
    }
    pmap_copy_page(&page_descriptors[0], &page_descriptors[1]);
    for (unsigned int i = 0; i < PAGE_SIZE; i++)
        ok &= pages[1][i] == (unsigned char)(i ^ (i >> 8));
    pmap_zero_page(&page_descriptors[1]);
    for (unsigned int i = 0; i < PAGE_SIZE; i++) {
        ok &= pages[1][i] == 0;
        ok &= pages[0][i] == (unsigned char)(i ^ (i >> 8));
    }

    csr_write(LA_CSR_CRMD, mode);
    probe_mmu_active = 0;
    loongarch_tlb_flush_all();
    csr_write(LA_CSR_DMW0, window);
    csr_write(LA_CSR_DMW1, ram_window);
    csr_write(LA_CSR_PGDL, low);
    csr_write(LA_CSR_PGDH, high);
    csr_write(LA_CSR_ASID, asid);
    csr_write(LA_CSR_STLBPS, ps);
    csr_write(LA_CSR_TLBRENTRY, entry);
    if (!ok)
        panic("MMU mapping or page-content assertions");
    if (probe_mmu_faults != 12)
        panic("MMU expected twelve recoverable faults");
    if (probe_mmu_nx != 1)
        panic("MMU expected one execute-protection fault");
    if (mmu_pcb.pcb_onfault != NULL)
        panic("MMU recovery handler left installed");
    return 1;
}

/* Managed fixtures detach their own PVs. Never fake a UVM PV removal. */
void
pmap_remove_pv(paddr_t pa, pmap_t pm, vaddr_t va)
{
    (void)pa; (void)pm; (void)va;
    panic("probe entered managed-page removal without UVM");
}
