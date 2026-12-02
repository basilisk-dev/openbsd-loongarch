/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <assert.h>

long
lazy_arguments(long seed, long a0, long a1, long a2, long a3, long a4,
    long a5, long a6, long a7, long a8, long a9,
    double d0, double d1, double d2, double d3, double d4,
    double d5, double d6, double d7, double d8, double d9)
{
    long integers[] = { a0, a1, a2, a3, a4, a5, a6, a7, a8, a9 };
    double doubles[] = { d0, d1, d2, d3, d4, d5, d6, d7, d8, d9 };

    for (int i = 0; i < 10; i++) {
        assert(integers[i] == seed + i);
        assert(doubles[i] == seed + i + 0.25);
    }
    return seed + 123;
}
