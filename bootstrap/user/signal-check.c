/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <signal.h>
#include <errno.h>
#include <unistd.h>
/* Test the MD entry directly; pthread cancellation needs the complete libc. */
extern int _thread_sys_sigsuspend(const sigset_t *);
static volatile sig_atomic_t delivered;
static void
handler(int signo)
{
    if (signo == SIGUSR1)
        delivered++;
}
int
check_signals(void)
{
    struct sigaction action = { .sa_handler = handler };
    sigset_t block, original, pending, empty, current;
    _Static_assert(sizeof(sigset_t) == 4, "MD signal wrappers store four bytes");
    sigemptyset(&block);
    sigemptyset(&empty);
    sigaddset(&block, SIGUSR1);
    if (sigaction(SIGUSR1, &action, 0) ||
        sigprocmask(SIG_BLOCK, &block, &original))
        return 40;
    if (kill(getpid(), SIGUSR1) || sigpending(&pending) ||
        !sigismember(&pending, SIGUSR1) || delivered)
        return 41;
    if (_thread_sys_sigsuspend(&empty) != -1 || errno != EINTR || delivered != 1)
        return 42;
    if (sigpending(&pending) || sigismember(&pending, SIGUSR1))
        return 43;
    /* A null set must ignore how, and sigsuspend must restore the old mask. */
    if (sigprocmask(-1, 0, &current) || !sigismember(&current, SIGUSR1))
        return 44;
    if (sigprocmask(-1, &empty, 0) != -1 || errno != EINVAL)
        return 45;
    if (sigprocmask(SIG_SETMASK, &original, 0))
        return 46;
    return 0;
}
