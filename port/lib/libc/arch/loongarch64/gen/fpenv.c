/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <float.h>
#include <ieeefp.h>

static inline uint32_t
read_fcsr(void)
{
    uint32_t value;
    __asm volatile("movfcsr2gr %0, $fcsr0" : "=r"(value));
    return value;
}
static inline void
write_fcsr(uint32_t value)
{
    __asm volatile("movgr2fcsr $fcsr0, %0" :: "r"(value) : "memory");
}
fp_rnd fpgetround(void) { return (read_fcsr() >> 8) & 3; }
DEF_WEAK(fpgetround);
fp_rnd
fpsetround(fp_rnd mode)
{
    uint32_t old = read_fcsr();
    write_fcsr((old & ~0x300U) | (((unsigned)mode & 3) << 8));
    return (old >> 8) & 3;
}
fp_except fpgetmask(void) { return read_fcsr() & 0x1f; }
fp_except
fpsetmask(fp_except mask)
{
    uint32_t old = read_fcsr();
    write_fcsr((old & ~0x1fU) | ((unsigned)mask & 0x1f));
    return old & 0x1f;
}
fp_except fpgetsticky(void) { return (read_fcsr() >> 16) & 0x1f; }
fp_except
fpsetsticky(fp_except sticky)
{
    uint32_t old = read_fcsr();
    write_fcsr((old & ~0x1f0000U) | (((unsigned)sticky & 0x1f) << 16));
    return (old >> 16) & 0x1f;
}
int
__flt_rounds(void)
{
    static const int map[4] = { 1, 0, 2, 3 };
    return map[(read_fcsr() >> 8) & 3];
}
DEF_STRONG(__flt_rounds);
