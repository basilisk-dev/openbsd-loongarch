/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>
#include <machine/frame.h>
#include <machine/pcb.h>
#include <machine/pte.h>
#include <machine/tlb.h>

/* A finite test fixture, not a replacement for the UVM allocator. The real
 * protection code sees two PV aliases of one explicitly registered page.
 * No insertion, allocation or removal through UVM is tested here.
 */
static struct vm_page fixture_page;
static struct pv_entry fixture_pv[2];
static vaddr_t fixture_va;
static int active, repaired, denied;

struct vm_page *
PHYS_TO_VM_PAGE(paddr_t pa)
{
    if (!active)
        panic("probe physical-page lookup outside fixture");
    return pa == fixture_page.phys_addr ? &fixture_page : NULL;
}

void
pmap_remove(pmap_t pm, vaddr_t start, vaddr_t end)
{
    (void)pm; (void)start; (void)end;
    panic("probe cannot remove managed mappings without UVM");
}

int
probe_protect_trap(struct trapframe *tf)
{
    unsigned long code;
    vm_prot_t access;

    if (!active || tf->tf_badv < fixture_va ||
        tf->tf_badv >= fixture_va + 2 * PAGE_SIZE)
        return 0;
    code = (tf->tf_estat >> LA_ESTAT_ECODE_SHIFT) & LA_ESTAT_ECODE_MASK;
    if (code == LA_ECODE_PIL || code == LA_ECODE_PNR)
        access = PROT_READ;
    else if (code == LA_ECODE_PIS || code == LA_ECODE_PME)
        access = PROT_WRITE;
    else
        return 0;
    if (pmap_fault_fixup(pmap_kernel(), tf->tf_badv, access)) {
        repaired++;
        return 1;
    }
    if (loongarch_copyfault(tf)) {
        denied++;
        return 1;
    }
    return 0;
}

int
probe_pmap_protect(vaddr_t va, paddr_t pa)
{
    pt_entry_t *pte[2];
    uint64_t value = 456, result;
    long resident = pmap_resident_count(pmap_kernel());
    long wired_before = pmap_wired_count(pmap_kernel());
    int ok = 1;

    memset(&fixture_page, 0, sizeof(fixture_page));
    fixture_page.phys_addr = pa;
    LIST_INIT(&fixture_page.mdpage.pv_list);
    fixture_va = va;
    active = 1;
    repaired = denied = 0;
    for (int i = 0; i < 2; i++) {
        pmap_kenter_pa(va + i * PAGE_SIZE, pa, PROT_READ | PROT_WRITE);
        pte[i] = pmap_pte_lookup(pmap_kernel(), va + i * PAGE_SIZE);
        *pte[i] = (*pte[i] | LA_PTE_MANAGED) & ~(LA_PTE_V | LA_PTE_D);
        fixture_pv[i].pv_pmap = pmap_kernel();
        fixture_pv[i].pv_va = va + i * PAGE_SIZE;
        LIST_INSERT_HEAD(&fixture_page.mdpage.pv_list, &fixture_pv[i], pv_link);
    }
    loongarch_tlb_flush_all();
    ok &= !pmap_is_referenced(&fixture_page) && !pmap_is_modified(&fixture_page);
    for (int i = 0; i < 2; i++)
        ok &= kcopy((void *)(va + i * PAGE_SIZE + 128), &result, 8) == 0;
    ok &= repaired == 2 && pmap_is_referenced(&fixture_page);
    ok &= !pmap_is_modified(&fixture_page);
    for (int i = 0; i < 2; i++)
        ok &= kcopy(&value, (void *)(va + i * PAGE_SIZE + 128), 8) == 0;
    ok &= repaired == 4 && pmap_is_modified(&fixture_page);
    ok &= pmap_clear_modify(&fixture_page);
    ok &= !pmap_clear_modify(&fixture_page);
    ok &= !((*pte[0] | *pte[1]) & LA_PTE_D);
    ok &= kcopy(&value, (void *)(va + PAGE_SIZE + 128), 8) == 0;
    ok &= repaired == 5 && pmap_is_modified(&fixture_page);
    ok &= pmap_clear_reference(&fixture_page);
    ok &= !pmap_clear_reference(&fixture_page);
    ok &= !((*pte[0] | *pte[1]) & (LA_PTE_V | LA_PTE_D));
    for (int i = 0; i < 2; i++) {
        ok &= kcopy((void *)(va + i * PAGE_SIZE + 128), &result, 8) == 0;
        ok &= result == value;
    }
    ok &= repaired == 7;
    ok &= kcopy(&value, (void *)(va + 128), 8) == 0;
    ok &= repaired == 8;
    pmap_page_protect(&fixture_page, PROT_READ);
    /* Requesting broader permissions later must not restore write access. */
    pmap_protect(pmap_kernel(), va, va + 2 * PAGE_SIZE,
        PROT_READ | PROT_WRITE | PROT_EXEC);
    for (int i = 0; i < 2; i++) {
        ok &= kcopy(&value, (void *)(va + i * PAGE_SIZE + 128), 8) == EFAULT;
        ok &= kcopy((void *)(va + i * PAGE_SIZE + 128), &result, 8) == 0;
        ok &= !pmap_fault_fixup(pmap_kernel(), va + i * PAGE_SIZE, PROT_EXEC);
        ok &= !pmap_fault_fixup(pmap_kernel(), va + i * PAGE_SIZE, PROT_READ);
    }
    ok &= denied == 2 && repaired == 8;
    /* Intersecting read-only with execute-only leaves no permitted access.
     * In particular a reference fault must not grant read access again. */
    pmap_protect(pmap_kernel(), va, va + PAGE_SIZE, PROT_EXEC);
    ok &= kcopy((void *)(va + 128), &result, 8) == EFAULT;
    ok &= denied == 3 && repaired == 8;
    ok &= !pmap_fault_fixup(pmap_kernel(), va, PROT_EXEC);
    {
        long wired = pmap_wired_count(pmap_kernel());
        pmap_unwire(pmap_kernel(), va);
        pmap_unwire(pmap_kernel(), va);
        ok &= pmap_wired_count(pmap_kernel()) == wired - 1;
    }
    for (int i = 0; i < 2; i++) {
        LIST_REMOVE(&fixture_pv[i], pv_link);
        *pte[i] &= ~LA_PTE_MANAGED;
    }
    pmap_kremove(va, 2 * PAGE_SIZE);
    ok &= pmap_resident_count(pmap_kernel()) == resident;
    ok &= pmap_wired_count(pmap_kernel()) == wired_before;
    active = 0;
    return ok;
}
