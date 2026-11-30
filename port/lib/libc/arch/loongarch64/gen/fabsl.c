/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <math.h>
long double fabsl(long double x) { return __builtin_fabsl(x); }
