/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <unistd.h>
#include <errno.h>
#include <limits.h>
int
check_heap(void)
{
    unsigned char *initial = sbrk(0);
    if (initial == (void *)-1)
        return 50;
    if (sbrk(8192) != initial)
        return 51;
    for (int i = 0; i < 8192; i++)
        initial[i] = (unsigned char)(i * 13);
    for (int i = 0; i < 8192; i++)
        if (initial[i] != (unsigned char)(i * 13))
            return 52;
    if (sbrk(-4096) != initial + 8192 || sbrk(0) != initial + 4096)
        return 53;
    if (brk(initial) || sbrk(0) != initial)
        return 54;
    if (sbrk(INT_MIN) != (void *)-1 || errno != ENOMEM || sbrk(0) != initial)
        return 55;
    if (brk(0) || sbrk(0) != initial)
        return 56;
    return 0;
}
