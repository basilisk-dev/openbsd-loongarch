/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/resource.h>
#include <sys/wait.h>
#include <link.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <err.h>
static _Thread_local volatile int tls = 17;
static int initialized, value = 42;
static int *const pointer = &value;
extern long __guard_local;
__attribute__((constructor)) static void prepare(void) { initialized = tls; }
static int inspected;
static int inspect(struct dl_phdr_info *info, size_t size, void *arg)
{
    (void)size;
    (void)arg;
    if (!info->dlpi_addr) errx(1, "static PIE has zero load bias");
    int relro = 0;
    for (int i = 0; i < info->dlpi_phnum; ++i) {
        const Elf_Phdr *ph = &info->dlpi_phdr[i];
        if (ph->p_type == PT_INTERP) errx(1, "static PIE has interpreter");
        if (ph->p_type != PT_GNU_RELRO || ph->p_memsz == 0) continue;
        volatile unsigned char *address = (void *)(info->dlpi_addr + ph->p_vaddr);
        pid_t child = fork();
        if (child == -1) err(1, "fork");
        if (child == 0) {
            struct rlimit limit = {0, 0};
            if (setrlimit(RLIMIT_CORE, &limit)) _exit(98);
            *address = *address;
            _exit(99);
        }
        int status;
        if (waitpid(child, &status, 0) != child || !WIFSIGNALED(status) ||
            WTERMSIG(status) != SIGSEGV) errx(1, "static PIE RELRO not protected");
        relro++;
    }
    if (!relro) errx(1, "static PIE has no RELRO");
    inspected++;
    return 0;
}
int main(int argc, char **argv)
{
    if (argc != 1 || !argv[0] || !getenv("PATH") || initialized != 17 ||
        tls != 17 || *pointer != 42 || !__guard_local)
        errx(1, "static PIE startup, relocation, constructor, guard or TLS failure");
    tls = 29;
    if (tls != 29 || dl_iterate_phdr(inspect, NULL) || inspected != 1)
        errx(1, "static PIE TLS or program header iteration failed");
    printf("STATIC_PIE_ADDRESS=%p\n", (void *)main);
    puts("STATIC_PIE_OK: self relocation, constructor, TLS, stack guard and RELRO");
    return 0;
}
