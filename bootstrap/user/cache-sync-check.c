/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

/* Two position-independent instruction sequences, including their return. */
__asm__(".text\n.balign 4\n"
    ".global cache_code_41\ncache_code_41:\n"
    "addi.w $a0, $zero, 41\njirl $zero, $ra, 0\n"
    ".global cache_code_42\ncache_code_42:\n"
    "addi.w $a0, $zero, 42\njirl $zero, $ra, 0\n");
extern const unsigned char cache_code_41[], cache_code_42[];

int
main(void)
{
    long pagesize = sysconf(_SC_PAGESIZE);
    assert(pagesize > 0);
    unsigned char *code = mmap(NULL, pagesize, PROT_READ | PROT_WRITE,
        MAP_PRIVATE | MAP_ANON, -1, 0);
    assert(code != MAP_FAILED);
    for (int iteration = 0; iteration < 100; iteration++) {
        assert(mprotect(code, pagesize, PROT_READ | PROT_WRITE) == 0);
        memcpy(code, iteration & 1 ? cache_code_42 : cache_code_41, 8);
        assert(mprotect(code, pagesize, PROT_READ | PROT_EXEC) == 0);
        __builtin___clear_cache((char *)code, (char *)code + 8);
        assert(((int (*)(void))code)() == 41 + (iteration & 1));
    }
    assert(munmap(code, pagesize) == 0);
    puts("CACHE_SYNC_OK: 100 executable-page rewrites and native calls");
    return 0;
}
