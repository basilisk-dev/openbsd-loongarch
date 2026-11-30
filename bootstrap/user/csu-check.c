/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/reboot.h>
#include <sys/wait.h>
#include <errno.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <tib.h>
static _Thread_local volatile int initialized_tls = 123;
static _Thread_local volatile int zero_tls;
static int constructed;
static int child_output = -1;
__attribute__((destructor)) static void finish(void)
{
    if (child_output >= 0)
        (void)write(child_output, "D", 1);
}
static void exit_hook(void)
{
    if (child_output >= 0)
        (void)write(child_output, "A", 1);
}
__attribute__((constructor)) static void prepare(void)
{
    constructed = initialized_tls == 123 && zero_tls == 0;
    zero_tls = 456;
}
int main(int argc, char **argv, char **envp)
{
    if (argc < 1 || !argv || !argv[0] || !envp || !constructed ||
        initialized_tls != 123 || zero_tls != 456 || !TCB_GET())
        return 100;
    if (close(-1) != -1 || errno != EBADF)
        return 101;
    char *p = malloc(128);
    if (!p)
        return 102;
    if (snprintf(p, 128, "%s:%d", "OpenBSD", 80) != 10 ||
        strcmp(p, "OpenBSD:80"))
        return 103;
    volatile long double a = 1.25L, b = 2.5L;
    long double product = a * b;
    if (product != 3.125L || snprintf(p, 128, "%.3Lf", product) != 5 ||
        strcmp(p, "3.125"))
        return 105;
    free(p);
    int fds[2], status;
    if (pipe(fds))
        return 106;
    pid_t child = fork();
    if (child == -1)
        return 107;
    if (child == 0) {
        close(fds[0]);
        child_output = fds[1];
        initialized_tls = 789;
        if (atexit(exit_hook))
            return 108;
        return 37; /* Exercise release exit(), atexit and fini arrays. */
    }
    close(fds[1]);
    char markers[2];
    for (int i = 0; i < 2; i++)
        if (read(fds[0], markers+i, 1) != 1)
            return 109;
    close(fds[0]);
    if (waitpid(child, &status, 0) != child || !WIFEXITED(status) ||
        WEXITSTATUS(status) != 37 || markers[0] != 'A' || markers[1] != 'D' ||
        initialized_tls != 123)
        return 110;
    reboot(RB_HALT | RB_POWERDOWN);
    return 104;
}
__asm__(".section .note.openbsd.ident,\"a\",@note\n"
    ".p2align 2\n.long 8,4,1\n.asciz \"OpenBSD\"\n.long 0\n.previous\n");
