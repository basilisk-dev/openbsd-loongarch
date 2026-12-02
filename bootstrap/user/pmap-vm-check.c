/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/mman.h>
#include <sys/wait.h>
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int
main(void)
{
    long page = sysconf(_SC_PAGESIZE);
    assert(page > 0);
    size_t length = 64 * (size_t)page;
    volatile unsigned *shared = mmap(NULL, page, PROT_READ | PROT_WRITE,
        MAP_ANON | MAP_SHARED, -1, 0);
    assert(shared != MAP_FAILED);
    for (unsigned round = 0; round < 64; round++) {
        unsigned char *mapping = mmap(NULL, length, PROT_NONE,
            MAP_ANON | MAP_PRIVATE, -1, 0);
        assert(mapping != MAP_FAILED);
        assert(mprotect(mapping, length, PROT_READ | PROT_WRITE) == 0);
        for (unsigned i = 0; i < 64; i++)
            *(uint64_t *)(mapping + i * page) = ((uint64_t)round << 32) | i;
        pid_t child = fork();
        assert(child != -1);
        if (child == 0) {
            for (unsigned i = 0; i < 64; i++) {
                uint64_t *value = (void *)(mapping + i * page);
                if (*value != (((uint64_t)round << 32) | i))
                    _exit(1);
                *value ^= UINT64_C(0xffffffffffffffff);
            }
            *shared = round + 1;
            if (munmap(mapping, length) != 0)
                _exit(2);
            _exit(0);
        }
        int status;
        assert(waitpid(child, &status, 0) == child);
        assert(WIFEXITED(status) && WEXITSTATUS(status) == 0);
        assert(*shared == round + 1);
        assert(mprotect(mapping, length, PROT_READ) == 0);
        for (unsigned i = 0; i < 64; i++)
            assert(*(uint64_t *)(mapping + i * page) ==
                (((uint64_t)round << 32) | i));
        assert(mprotect(mapping, length, PROT_NONE) == 0);
        assert(munmap(mapping, length) == 0);
    }
    assert(munmap((void *)shared, page) == 0);
    puts("PMAP_VM_OK: 64 fork/COW/shared/protect/unmap cycles, 4096 private pages");
    return 0;
}
