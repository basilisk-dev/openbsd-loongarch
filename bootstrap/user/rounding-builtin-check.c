/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <assert.h>
#include <ieeefp.h>
#include <stdio.h>

int
main(void)
{
    static const int expected[] = { 1, 0, 2, 3 };
    fp_rnd original = fpgetround();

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
    fpsetround(original);
    puts("ROUNDING_BUILTIN_OK: all modes, repeated changes, unchanged FCSR");
    return 0;
}
