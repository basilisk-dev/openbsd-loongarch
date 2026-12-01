/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/sysctl.h>
#include <sys/wait.h>
#include <err.h>
#include <stdint.h>
#include <stdio.h>
#include <unistd.h>

int
main(void)
{
    const size_t length = 5ULL << 30;
    const size_t stride = 4096 / sizeof(uint64_t);
    uint64_t physical;
    size_t size = sizeof(physical);
    int mib[] = { CTL_HW, HW_PHYSMEM64 };
    struct rlimit limit;
    if (sysctl(mib, 2, &physical, &size, NULL, 0) || physical < (8ULL << 30))
        errx(1, "8 GiB physical memory was not reported");
    if (getpagesize() != 4096) errx(1, "unexpected page size");
    if (getrlimit(RLIMIT_DATA, &limit)) err(1, "getrlimit");
    limit.rlim_cur = 6ULL << 30;
    if (setrlimit(RLIMIT_DATA, &limit)) err(1, "setrlimit");
    volatile uint64_t *memory = mmap(NULL, length, PROT_READ | PROT_WRITE,
        MAP_ANON | MAP_PRIVATE, -1, 0);
    if (memory == MAP_FAILED) err(1, "mmap 5 GiB");
    puts("MEMORY_MAPPED: touching 5 GiB");
    fflush(stdout);
    for (size_t i = 0; i < length / sizeof(*memory); i += stride) {
        if (memory[i] || memory[i + stride - 1]) errx(1, "nonzero new page");
        uint64_t value = i ^ UINT64_C(0x9e3779b97f4a7c15);
        memory[i] = value;
        memory[i + stride - 1] = ~value;
    }
    puts("MEMORY_TOUCHED: checking fork copy-on-write isolation");
    fflush(stdout);
    pid_t child = fork();
    if (child == -1) err(1, "fork");
    if (child == 0) {
        for (size_t i = 0; i < length / sizeof(*memory); i += (1U << 20) / sizeof(*memory))
            memory[i] = 0;
        _exit(0);
    }
    int status;
    if (waitpid(child, &status, 0) != child || !WIFEXITED(status) || WEXITSTATUS(status))
        errx(1, "child failed");
    for (size_t i = 0; i < length / sizeof(*memory); i += stride) {
        uint64_t value = i ^ UINT64_C(0x9e3779b97f4a7c15);
        if (memory[i] != value || memory[i + stride - 1] != ~value)
            errx(1, "page corruption at byte %llu", (unsigned long long)(i * sizeof(*memory)));
    }
    if (munmap((void *)memory, length)) err(1, "munmap");
    puts("MEMORY_OK: 8 GiB guest, 5 GiB page contents and fork isolation");
    return 0;
}
