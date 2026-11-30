/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef PORT_MAKE_COMPAT_H
#define PORT_MAKE_COMPAT_H
#include <sys/types.h>
#include <time.h>
#include <bsd/sys/time.h>
#include <signal.h>
/* Linux has no SIGINFO; SIGUSR1 requests make job status. */
#define SIGINFO SIGUSR1
#include <bsd/stdlib.h>
#include <bsd/string.h>
#include <bsd/stdio.h>
#include <bsd/unistd.h>
#define __dead __attribute__((__noreturn__))
#define __unused __attribute__((__unused__))
/* Linux-host tool only: no pledge sandbox is provided. */
static inline int pledge(const char *p, const char *e)
{ (void)p; (void)e; return 0; }
#endif
