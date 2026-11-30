/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/atomic.h>

_Static_assert(__atomic_always_lock_free(4, 0), "native word atomics");
_Static_assert(__atomic_always_lock_free(8, 0), "native doubleword atomics");

int
probe_atomics(void)
{
    volatile unsigned int word = 0x80000000U;
    volatile unsigned long wide = 0x123456789abcdef0UL;
    void *volatile pointer = (void *)0;
    int a, b;

    atomic_setbits_int(&word, 3);
    atomic_clearbits_int(&word, 1);
    if (word != 0x80000002U)
        return 0;
    if (atomic_cas_uint(&word, 0, 7) != 0x80000002U || word != 0x80000002U)
        return 0;
    if (atomic_cas_uint(&word, 0x80000002U, 9) != 0x80000002U || word != 9)
        return 0;
    if (atomic_swap_uint(&word, 0xffffffffU) != 9 ||
        atomic_add_int_nv(&word, 1) != 0)
        return 0;
    if (atomic_cas_ulong(&wide, 0, 1) != 0x123456789abcdef0UL ||
        atomic_swap_ulong(&wide, 0xffffffffffffffffUL) != 0x123456789abcdef0UL ||
        atomic_add_long_nv(&wide, 1) != 0)
        return 0;
    if (atomic_cas_ptr(&pointer, 0, &a) != 0 ||
        atomic_cas_ptr(&pointer, &b, 0) != &a ||
        atomic_swap_ptr(&pointer, &b) != &a || pointer != &b)
        return 0;
    membar_enter();
    membar_exit();
    membar_producer();
    membar_consumer();
    membar_sync();
    virtio_membar_producer();
    virtio_membar_consumer();
    virtio_membar_sync();
    return 1;
}
