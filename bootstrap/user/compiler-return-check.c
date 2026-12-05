/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <stdio.h>
__attribute__((noinline)) long leaf(long a, long b) { return a*7+b; }
__attribute__((noinline)) long array(long seed) {
    volatile unsigned char data[64]; long sum=0;
    for (int i=0;i<64;i++) { data[i]=(seed+i)&255; sum+=data[i]; }
    return sum;
}
__attribute__((noinline)) long nonleaf(long x) { return leaf(x,5)+array(x); }
int main(void) {
    if (leaf(3,4)!=25 || array(10)!=2656 || nonleaf(3)!=2234) return 1;
    puts("COMPILER_RETURN_PROGRAM_OK"); return 0;
}
