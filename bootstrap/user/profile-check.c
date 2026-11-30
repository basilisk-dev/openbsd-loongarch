/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/gmon.h>
#include <stdint.h>
/* Test-owned profiling storage; the arc collector is release mcount.c. */
int __isthreaded;
struct gmonparam _gmonparam = { .state = GMON_PROF_OFF };
static u_short froms[16];
static struct tostruct tos[8];
extern long profile_call(void);
extern long profile_sample(long, double);
extern char profile_frompc[];
int
check_profiling(void)
{
    struct gmonparam *p = &_gmonparam;
    p->froms = froms;
    p->tos = tos;
    p->tolimit = 8;
    p->lowpc = (uintptr_t)profile_frompc;
    p->textsize = sizeof(froms) * HASHFRACTION;
    p->hashfraction = HASHFRACTION;
    p->state = GMON_PROF_ON;
    for (int i = 0; i < 4; i++)
        if (profile_call() != 42)
            return 90;
    p->state = GMON_PROF_OFF;
    if (tos[0].link != 1 || froms[0] != 1 || tos[1].count != 4 ||
        tos[1].selfpc < (uintptr_t)profile_sample ||
        tos[1].selfpc >= (uintptr_t)profile_sample + 256)
        return 91;
    if (profile_call() != 42 || tos[1].count != 4)
        return 92;
    return 0;
}
