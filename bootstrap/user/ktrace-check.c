/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/wait.h>
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <string.h>
#include <unistd.h>

static volatile sig_atomic_t caught;
static void handler(int sig) { caught = sig; }

int
main(void)
{
    char data[16] = {0};
    int fd = open("trace-data", O_CREAT | O_EXCL | O_RDWR, 0600);
    assert(fd >= 0);
    assert(write(fd, "loong-ktrace", 12) == 12);
    assert(lseek(fd, 0, SEEK_SET) == 0);
    assert(read(fd, data, sizeof(data)) == 12);
    assert(strcmp(data, "loong-ktrace") == 0);
    assert(close(fd) == 0);
    assert(unlink("trace-data") == 0);
    assert(open("trace-data", O_RDONLY) == -1 && errno == ENOENT);
    assert(signal(SIGUSR1, handler) != SIG_ERR);
    assert(kill(getpid(), SIGUSR1) == 0);
    assert(caught == SIGUSR1);
    pid_t child = fork();
    assert(child != -1);
    if (child == 0) {
        execl("/bin/echo", "echo", "KTRACE_CHILD_OK", (char *)0);
        _exit(1);
    }
    int status;
    assert(waitpid(child, &status, 0) == child);
    assert(WIFEXITED(status) && WEXITSTATUS(status) == 0);
    return 0;
}
