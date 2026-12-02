/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <assert.h>
#include <ieeefp.h>
#include <stdio.h>

int
main(void)
{
    static const int expected[] = { 1, 0, 2, 3 };
    fp_rnd original = fpgetround();
    fp_except original_mask = fpsetmask(0);
    fp_except original_sticky = fpsetsticky(FP_X_DZ | FP_X_IMP);

    for (int iteration = 0; iteration < 4; iteration++) {
        for (int mode = 0; mode < 4; mode++) {
            unsigned before, after;
            fpsetround(mode);
            __asm volatile("movfcsr2gr %0, $fcsr0" : "=r"(before));
            int result = __builtin_flt_rounds();
            __asm volatile("movfcsr2gr %0, $fcsr0" : "=r"(after));
            assert(result == expected[mode]);
            assert(before == after);
            assert(fpgetround() == mode);
        }
    }
    for (int iteration = 0; iteration < 4; iteration++) {
        for (int mode = 0; mode < 4; mode++) {
            unsigned before, after;
            __asm volatile("movfcsr2gr %0, $fcsr0" : "=r"(before));
            __builtin_set_flt_rounds(mode);
            __asm volatile("movfcsr2gr %0, $fcsr0" : "=r"(after));
            assert(__builtin_flt_rounds() == mode);
            assert(fpgetround() == expected[mode]);
            assert((before & ~0x300U) == (after & ~0x300U));
            static const double positive[] = { 1, 2, 2, 1 };
            static const double negative[] = { -1, -2, -1, -2 };
            double p, n;
            __asm volatile("frint.d %0, %1" : "=f"(p) : "f"(1.5));
            __asm volatile("frint.d %0, %1" : "=f"(n) : "f"(-1.5));
            assert(p == positive[mode]);
            assert(n == negative[mode]);
        }
    }
    fpsetround(original);
    fpsetsticky(original_sticky);
    fpsetmask(original_mask);
    puts("ROUNDING_BUILTIN_OK: query/set modes, repeated changes, preserved FCSR fields");
    return 0;
}
