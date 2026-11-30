/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <machine/spinlock.h>
/* Callers provide the acquire/release barriers around this lock operation. */
int
_atomic_lock(volatile _atomic_lock_t *lock)
{
    return __atomic_exchange_n(lock, _ATOMIC_LOCK_LOCKED, __ATOMIC_RELAXED)
        != _ATOMIC_LOCK_UNLOCKED;
}
