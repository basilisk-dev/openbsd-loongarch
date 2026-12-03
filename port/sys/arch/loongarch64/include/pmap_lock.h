/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_PMAP_LOCK_H_
#define _MACHINE_PMAP_LOCK_H_
/* Serializes shared page tables, PV lists and pmap statistics. Nesting on
 * the same CPU is allowed; no sleeping while held. Each enter's saved
 * interrupt state must be paired with its corresponding leave.
 */
unsigned long loongarch_pmap_lock(void);
void loongarch_pmap_unlock(unsigned long);
/* Register boot CPU first, then each secondary after its TLB IPI handler is
 * ready and before it can run kernel work. Registered CPUs cannot be offlined.
 * Every registered CPU must remain able to service TLB requests.
 */
void loongarch_pmap_cpu_register(void);
/* Caller holds the shared pmap lock. */
void loongarch_pmap_invalidate(void);
struct pmap;
/* Destruction only: the final reference has been released, so no remote
 * CPU may legitimately start using this pmap. Not an active-set snapshot
 * for selecting shootdown targets; invalidation always broadcasts. */
int loongarch_pmap_remote_active(struct pmap *);
#endif
