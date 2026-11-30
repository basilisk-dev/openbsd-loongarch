/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/timetc.h>
static int
tc_get_timecount(struct timekeep *tk, u_int *count)
{
    uint64_t value;
    if (tk->tk_user != TC_TB)
        return -1;
    __asm volatile("rdtime.d %0, $zero" : "=r"(value));
    *count = value;
    return 0;
}
int (*const _tc_get_timecount)(struct timekeep *, u_int *) = tc_get_timecount;
