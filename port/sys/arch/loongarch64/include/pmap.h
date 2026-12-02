/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_PMAP_H_
#define _MACHINE_PMAP_H_
#ifndef _LOCORE
#include <sys/mutex.h>
#include <sys/queue.h>

struct pv_entry;
struct vm_page_md {
    struct mutex pv_mtx;
    LIST_HEAD(, pv_entry) pv_list;
};
#define VM_MDPAGE_INIT(pg) do { \
    mtx_init(&(pg)->mdpage.pv_mtx, IPL_VM); \
    LIST_INIT(&(pg)->mdpage.pv_list); \
} while (0)

#ifdef _KERNEL
#include <machine/pmap_lock.h>
typedef struct pmap *pmap_t;
struct pv_entry {
    LIST_ENTRY(pv_entry) pv_link;
    pmap_t pv_pmap;
    vaddr_t pv_va;
};
extern struct pool pmap_pv_pool;
void pmap_remove_pv(paddr_t, pmap_t, vaddr_t);
struct pmap {
    struct mutex pm_mtx;
    uint64_t *pm_root;
    paddr_t pm_rootpa;
    unsigned int pm_refs;
    unsigned int pm_asid;
    unsigned long pm_asid_generation;
    struct pmap_statistics pm_stats;
};
extern struct pmap kernel_pmap_;
#define pmap_kernel() (&kernel_pmap_)
#define pmap_resident_count(pm) ((pm)->pm_stats.resident_count)
#define pmap_wired_count(pm) ((pm)->pm_stats.wired_count)
#define PMAP_PA_MASK (~(paddr_t)PAGE_MASK)
#define PMAP_NOCACHE 0x1
#define PMAP_DEVICE 0x2
#define PG_PMAP_MOD PG_PMAP0
#define PG_PMAP_REF PG_PMAP1
#define PG_PMAP_EXE PG_PMAP2
#define PHYS_TO_DMAP(pa) ((vaddr_t)(pa) | DMAP_MIN_ADDRESS)
#define PMAP_GROWKERNEL
/* The entire configured user VA interval is usable; no MMU holes to reserve. */
#define pmap_remove_holes(vm) ((void)(vm))
/* No CPU register retains a translation of the user stack. Keep PGDL active:
 * exec may reuse this pmap without another pmap_activate call. */
#define pmap_unuse_final(p) ((void)(p))
/* Internal walkers: caller holds the shared pmap lock or owns an unpublished
 * pmap exclusively. The lock also protects PV lists and statistics.
 */
uint64_t *pmap_pte_lookup(pmap_t, vaddr_t);
int pmap_extract_locked(pmap_t, vaddr_t, paddr_t *);
extern vaddr_t pmap_maxkvaddr;
vaddr_t pmap_growkernel_alloc(vaddr_t, int (*)(void *, paddr_t *), void *);
paddr_t pmap_table_alloc(int);
void pmap_table_free(paddr_t);
void pmap_release_tables(pmap_t, void (*)(paddr_t, void *), void *);
void pmap_switch(pmap_t);
/* Physical bounds are page aligned. The caller owns the contiguous table
 * arena and must exclude [table_start, returned end) from UVM free memory.
 */
struct pmap_bootstrap_info {
    paddr_t kernel_start, text_end, rodata_end, kernel_end;
    paddr_t table_start, table_end;
};
paddr_t pmap_bootstrap(const struct pmap_bootstrap_info *);
int pmap_fault_fixup(pmap_t, vaddr_t, vm_prot_t);
void pmap_init_percpu(void);
void pmap_postinit(void);
#endif
#endif
#endif
