/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_ATOMIC_H_
#define _MACHINE_ATOMIC_H_

/* Full completion barrier, including MMIO. Keep the conservative form until
 * weaker DBAR hints have been validated on the supported CPU implementations.
 */
#define __loongarch_membar() __asm__ volatile("dbar 0" ::: "memory")
#define membar_enter()       __loongarch_membar()
#define membar_exit()        __loongarch_membar()
#define membar_producer()    __loongarch_membar()
#define membar_consumer()    __loongarch_membar()
#define membar_sync()        __loongarch_membar()

#ifdef _KERNEL
/* Device ordering remains necessary on uniprocessor kernels. */
#define virtio_membar_producer() __loongarch_membar()
#define virtio_membar_consumer() __loongarch_membar()
#define virtio_membar_sync()     __loongarch_membar()

static __inline void
atomic_setbits_int(volatile unsigned int *p, unsigned int bits)
{
    (void)__atomic_fetch_or(p, bits, __ATOMIC_SEQ_CST);
}

static __inline void
atomic_clearbits_int(volatile unsigned int *p, unsigned int bits)
{
    (void)__atomic_fetch_and(p, ~bits, __ATOMIC_SEQ_CST);
}
#endif
#endif
