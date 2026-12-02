/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_PMAP_LOCK_H_
#define _MACHINE_PMAP_LOCK_H_
/* Serializes shared page tables, PV lists and pmap statistics. Nesting on
 * the same CPU is allowed; no sleeping while held. Each enter's saved
 * interrupt state must be paired with its corresponding leave.
 */
unsigned long loongarch_pmap_lock(void);
void loongarch_pmap_unlock(unsigned long);
#endif
