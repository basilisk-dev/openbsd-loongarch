/* Host-only compatibility for the pristine OpenBSD yacc sources. */
#ifndef OPENBSD_YACC_HOST_COMPAT_H
#define OPENBSD_YACC_HOST_COMPAT_H
#include <stdlib.h>
#include <string.h>
#include <bsd/string.h>
#ifndef __dead
#define __dead __attribute__((__noreturn__))
#endif
static inline int
pledge(const char *promises, const char *execpromises)
{
    (void)promises;
    (void)execpromises;
    return 0;
}
#endif
