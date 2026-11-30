/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Compiled with -pg: exercise compiler-generated instrumentation. */
long
profile_sample(long value, double fraction)
{
    return value + (long)fraction;
}
