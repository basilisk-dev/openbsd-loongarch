/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <math.h>
double fabs(double x) { return __builtin_fabs(x); }
