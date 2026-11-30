/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
/* Cancellation and thread callback wrappers need the complete libc. */
extern pid_t _thread_sys_vfork(void) __attribute__((returns_twice));
int
check_processes(void)
{
    int status;
    pid_t child = _thread_sys_vfork();
    if (child == 0)
        _exit(37);
    if (child < 0)
        return 60;
    if (wait4(child, &status, 0, 0) != child)
        return 61;
    if (!WIFEXITED(status) || WEXITSTATUS(status) != 37)
        return 62;
    return 0;
}
