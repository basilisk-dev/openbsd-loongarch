/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Test supervisor, not a replacement for the release init daemon. */
#include <sys/reboot.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <errno.h>
#include <fcntl.h>
#include <string.h>
#include <unistd.h>
char shell_output[4096];
int main(void)
{
    int fds[2], status;
    if (pipe(fds)) return 120;
    pid_t child = fork();
    if (child == -1) return 121;
    if (child == 0) {
        close(fds[0]);
        if (dup2(fds[1], 1) < 0 || dup2(fds[1], 2) < 0) _exit(122);
        if (fds[1] > 2) close(fds[1]);
        int input = open("/etc/port-status", O_RDONLY);
        if (input < 0 || dup2(input, 0) < 0) _exit(123);
        if (input > 2) close(input);
        char *argv[] = { "/bin/sh", "/etc/shell-check.sh", NULL };
        char *envp[] = { "PATH=/bin:/usr/bin", "HOME=/", "TERM=dumb", NULL };
        execve(argv[0], argv, envp);
        _exit(124);
    }
    close(fds[1]);
    size_t used = 0;
    for (;;) {
        ssize_t n = read(fds[0], shell_output+used, sizeof(shell_output)-1-used);
        if (n < 0 && errno == EINTR) continue;
        if (n < 0) return 125;
        if (n == 0) break;
        used += n;
        if (used == sizeof(shell_output)-1) return 126;
    }
    close(fds[0]);
    int console = open("/dev/console", O_WRONLY);
    struct stat st;
    if (console < 0 || fstat(console, &st) || !S_ISCHR(st.st_mode) ||
        st.st_rdev != 0 || st.st_uid != 0 || st.st_gid != 0 ||
        (st.st_mode & 0777) != 0600)
        return 131;
    if (write(console, shell_output, used) != (ssize_t)used) return 132;
    close(console);
    if (waitpid(child, &status, 0) != child || !WIFEXITED(status)) return 127;
    if (WEXITSTATUS(status)) return WEXITSTATUS(status);
    if (strcmp(shell_output, "OpenBSD release shell: PASS\n")) return 128;
    reboot(RB_HALT | RB_POWERDOWN);
    return 129;
}
