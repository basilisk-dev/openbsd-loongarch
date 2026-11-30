/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_SYSARCH_H_
#define _MACHINE_SYSARCH_H_
#include <sys/types.h>

#define LOONGARCH_SYNC_ICACHE 0
struct loongarch_sync_icache_args {
    uint64_t addr;
    size_t len;
};

#ifndef _KERNEL
#include <sys/cdefs.h>
__BEGIN_DECLS
int sysarch(int, void *);
__END_DECLS
#endif
#endif
