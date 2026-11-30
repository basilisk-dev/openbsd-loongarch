/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/utsname.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <signal.h>
#include <stdlib.h>
#include <unistd.h>
#include <err.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
static _Thread_local volatile int tls = 7;
static int initialized;
__attribute__((constructor)) static void init(void) { initialized = tls; }
__attribute__((noinline)) static void format(char *out, const char *machine)
{
    char local[128];
    snprintf(local, sizeof(local), "SDK:%s:%d", machine, initialized);
    strcpy(out, local);
}
extern long __guard_local;
static volatile size_t overflow_size = 96;
__attribute__((noinline)) static void corrupt_stack(size_t count)
{
    volatile char buffer[32];
    for (size_t i = 0; i < count; i++)
        buffer[i] = 'X';
}
static void unexpected_handler(int sig) { _exit(99); }
static void check_stack_protector(const char *program)
{
    int status, pipefd[2];
    long fresh_guard = 0;
    pid_t child;
    if (__guard_local == 0) errx(1, "uninitialized stack guard");
    if (pipe(pipefd) == -1) err(1, "pipe");
    child = fork();
    if (child == -1) err(1, "fork guard");
    if (child == 0) {
        close(pipefd[0]);
        if (dup2(pipefd[1], STDOUT_FILENO) == -1) _exit(90);
        close(pipefd[1]);
        execl(program, program, "--guard-probe", (char *)NULL);
        _exit(91);
    }
    close(pipefd[1]);
    ssize_t got = read(pipefd[0], &fresh_guard, sizeof(fresh_guard));
    close(pipefd[0]);
    if (waitpid(child, &status, 0) != child || !WIFEXITED(status) ||
        WEXITSTATUS(status) != 0 || got != sizeof(fresh_guard) ||
        fresh_guard == 0 || fresh_guard == __guard_local)
        errx(1, "exec guard randomization");
    child = fork();
    if (child == -1) err(1, "fork overflow");
    if (child == 0) {
        struct rlimit limit = {0, 0};
        sigset_t mask;
        if (setrlimit(RLIMIT_CORE, &limit) ||
            signal(SIGABRT, unexpected_handler) == SIG_ERR) _exit(92);
        sigemptyset(&mask);
        sigaddset(&mask, SIGABRT);
        if (sigprocmask(SIG_BLOCK, &mask, NULL)) _exit(93);
        corrupt_stack(overflow_size);
        _exit(94);
    }
    if (waitpid(child, &status, 0) != child || !WIFSIGNALED(status) ||
        WTERMSIG(status) != SIGABRT)
        errx(1, "stack protector did not abort child: status %#x", status);
    puts("SSP_OK: randomized exec guard and fatal stack-overflow detection");
}
int main(int argc, char **argv)
{
    if (argc == 2 && strcmp(argv[1], "--guard-probe") == 0)
        return write(STDOUT_FILENO, &__guard_local, sizeof(__guard_local)) != sizeof(__guard_local);
    struct utsname name;
    char result[128];
    volatile long double a = 1.25L, b = 2.5L;
    volatile double value = 9.0;
    if (uname(&name) || strcmp(name.machine, "loongarch64"))
        errx(1, "machine identity");
    format(result, name.machine);
    if (strcmp(result, "SDK:loongarch64:7") || a*b != 3.125L || sqrt(value) != 3.0)
        errx(1, "runtime or ABI mismatch");
    tls = 19;
    if (tls != 19) errx(1, "native TLS write");
    check_stack_protector(argv[0]);
    puts("SDK_OK: Clang driver link, libc/libm, binary128, constructors and native TLS");
    return 0;
}
