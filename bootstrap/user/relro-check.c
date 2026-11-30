/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <link.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <err.h>
static int value;
int *const relro_pointer = &value;
extern int shared_function(int);
static int checked;
static int
inspect(struct dl_phdr_info *info, size_t size, void *arg)
{
    (void)size;
    (void)arg;
    if (info->dlpi_name[0] && !strstr(info->dlpi_name, "relro-check") &&
        !strstr(info->dlpi_name, "libc.so.") && !strstr(info->dlpi_name, "libport.so."))
        return 0;
    for (int i = 0; i < info->dlpi_phnum; i++) {
        const Elf_Phdr *ph = &info->dlpi_phdr[i];
        if (ph->p_type != PT_GNU_RELRO || ph->p_memsz == 0) continue;
        volatile unsigned char *address = (void *)(info->dlpi_addr + ph->p_vaddr);
        pid_t pid = fork();
        if (pid == -1) err(1, "fork");
        if (pid == 0) {
            struct rlimit limit = { 0, 0 };
            if (setrlimit(RLIMIT_CORE, &limit)) _exit(98);
            *address = *address;
            _exit(99);
        }
        int status;
        if (waitpid(pid, &status, 0) != pid || !WIFSIGNALED(status) ||
            WTERMSIG(status) != SIGSEGV)
            errx(1, "RELRO write not rejected in %s: %d", info->dlpi_name, status);
        checked++;
        return 0;
    }
    errx(1, "missing RELRO in %s", info->dlpi_name);
}
int
main(void)
{
    if (relro_pointer != &value || shared_function(0) != 40)
        errx(1, "relocations/constructor failed");
    if (dl_iterate_phdr(inspect, NULL) || checked != 3)
        errx(1, "expected 3 protected images, got %d", checked);
    puts("RELRO_OK: executable, libc and DSO reject writes");
    return 0;
}
