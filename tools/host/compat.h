/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef PORT_HOST_COMPAT_H
#define PORT_HOST_COMPAT_H

#include <sys/types.h>
#include <bsd/err.h>
#include <bsd/string.h>
#include <bsd/stdlib.h>

#define __dead __attribute__((__noreturn__))
/* config generates target device numbers, never Linux device numbers. */
#define major(x) (((unsigned)(x) >> 8) & 0xff)
#define minor(x) ((unsigned)((x) & 0xff) | (((x) & 0xffff0000) >> 8))
#define makedev(x,y) ((dev_t)((((x) & 0xff) << 8) | ((y) & 0xff) | (((y) & 0xffff00) << 8)))

/* Linux-host build tool only. This does not provide a pledge sandbox. */
static inline int
pledge(const char *promises, const char *execpromises)
{
    (void)promises;
    (void)execpromises;
    return 0;
}
#endif
