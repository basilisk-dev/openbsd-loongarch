/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef PORT_MAKE_COMPAT_H
#define PORT_MAKE_COMPAT_H
/* Use the release parser: make requires BSD reset/non-permuting semantics. */
#define getopt openbsd_make_getopt
#define getopt_long openbsd_make_getopt_long
#define getopt_long_only openbsd_make_getopt_long_only
#define optarg openbsd_make_optarg
#define opterr openbsd_make_opterr
#define optind openbsd_make_optind
#define optopt openbsd_make_optopt
#define optreset openbsd_make_optreset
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
