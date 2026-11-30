/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/wait.h>
#include <sys/ptrace.h>
#include <machine/reg.h>
#include <stdint.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

static const uint64_t original[4] __attribute__((aligned(32))) = {
    0x123456789abcdef0ULL, 0xfedcba9876543210ULL,
    0x1122334455667788ULL, 0x8877665544332211ULL
};
static const uint64_t changed[4] __attribute__((aligned(32))) = { 1, 2, 3, 4 };
static volatile sig_atomic_t caught;

static inline __attribute__((always_inline)) void
load_vector(const uint64_t *p)
{
    __asm__ volatile("xvld $xr24, %0, 0" :: "r"(p) : "$xr24", "memory");
}

static inline __attribute__((always_inline)) int
matches(const uint64_t *p)
{
    uint64_t actual[4] __attribute__((aligned(32)));
    __asm__ volatile("xvst $xr24, %0, 0" :: "r"(actual) : "memory");
    return memcmp(actual, p, sizeof(actual)) == 0;
}

static void
handler(int sig)
{
    load_vector(changed);
    caught = sig;
}

static int
check_ptrace(void)
{
    struct fpreg regs;
    int status;
    pid_t child = fork();
    if (child < 0) return 1;
    if (!child) {
        if (ptrace(PT_TRACE_ME, 0, NULL, 0)) _exit(10);
        load_vector(original);
        raise(SIGSTOP);
        _exit(matches(changed) ? 0 : 11);
    }
    if (waitpid(child, &status, 0) != child || !WIFSTOPPED(status) ||
        WSTOPSIG(status) != SIGSTOP) return 2;
    if (ptrace(PT_GETFPREGS, child, (caddr_t)&regs, 0)) return 3;
    if (regs.fp_f[24] != original[0] ||
        memcmp(regs.fp_upper[24], original + 1, sizeof(regs.fp_upper[24])))
        return 4;
    regs.fp_f[24] = changed[0];
    memcpy(regs.fp_upper[24], changed + 1, sizeof(regs.fp_upper[24]));
    if (ptrace(PT_SETFPREGS, child, (caddr_t)&regs, 0) ||
        ptrace(PT_CONTINUE, child, (caddr_t)1, 0)) return 5;
    if (waitpid(child, &status, 0) != child || !WIFEXITED(status) ||
        WEXITSTATUS(status)) return 6;
    return 0;
}

int
main(void)
{
    struct sigaction sa = { .sa_handler = handler };
    int status;
    pid_t child;
    sigemptyset(&sa.sa_mask);
    if (sigaction(SIGUSR1, &sa, NULL)) return 1;
    load_vector(original);
    if (!matches(original)) return 2;
    if (kill(getpid(), SIGUSR1) || caught != SIGUSR1 || !matches(original))
        return 3;
    child = fork();
    if (child < 0) return 4;
    if (!child) {
        if (!matches(original)) _exit(5);
        load_vector(changed);
        for (int i = 0; i < 20; i++) {
            usleep(1000);
            if (!matches(changed)) _exit(6);
        }
        _exit(0);
    }
    if (waitpid(child, &status, 0) != child || !WIFEXITED(status) ||
        WEXITSTATUS(status) || !matches(original)) return 7;
    if (check_ptrace()) return 8;
    puts("VECTOR_OK: LASX lanes survive signals, fork, scheduling and ptrace");
    return 0;
}
