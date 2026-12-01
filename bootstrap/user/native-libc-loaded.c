/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <errno.h>
#include <fcntl.h>
#include <link.h>
#include <setjmp.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#ifndef STATIC_CHECK
static int
loaded(struct dl_phdr_info *info, size_t size, void *arg)
{
    (void)size;
    if (info->dlpi_name &&
        strstr(info->dlpi_name, "/tmp/native-tools/usr/lib/libc.so."))
        *(int *)arg = 1;
    return 0;
}
#endif
static int
check_jumps(void)
{
    sigjmp_buf saved;
    sigset_t original, blocked, empty, current;
    sigemptyset(&blocked);
    sigaddset(&blocked, SIGUSR1);
    sigemptyset(&empty);
    if (sigprocmask(SIG_BLOCK, &blocked, &original)) return 1;
    int result = sigsetjmp(saved, 1);
    if (result == 0) {
        if (sigprocmask(SIG_SETMASK, &empty, NULL)) return 2;
        siglongjmp(saved, 37);
    }
    if (result != 37 || sigprocmask(SIG_BLOCK, NULL, &current) ||
        sigismember(&current, SIGUSR1) != 1) return 3;
    return sigprocmask(SIG_SETMASK, &original, NULL) != 0;
}
int
main(void)
{
#ifndef STATIC_CHECK
    int found = 0;
    dl_iterate_phdr(loaded, &found);
    if (!found) return 1;
#endif
    errno = 0;
    if (fcntl(-1, F_GETFD) != -1 || errno != EBADF) return 2;
    unsigned char *allocation = calloc(257, 1);
    if (!allocation) return 3;
    for (unsigned i = 0; i < 257; i++) {
        if (allocation[i] != 0) return 4;
        allocation[i] = (unsigned char)i;
    }
    unsigned char *grown = realloc(allocation, 8192);
    if (!grown) { free(allocation); return 5; }
    for (unsigned i = 0; i < 257; i++)
        if (grown[i] != (unsigned char)i) return 6;
    free(grown);
    if (check_jumps()) return 7;
#ifdef STATIC_CHECK
    puts("NATIVE_LIBC_STATIC_OK: errno, allocation and signal-preserving longjmp");
#else
    puts("NATIVE_LIBC_LOADED_OK: native shared libc, errno, allocation and signal-preserving longjmp");
#endif
    return 0;
}
