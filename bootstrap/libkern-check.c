/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <lib/libkern/libkern.h>

_Static_assert(sizeof(void *) == 8, "LP64 pointers");
_Static_assert(sizeof(long) == 8 && sizeof(int) == 4, "LP64 integers");
_Static_assert(sizeof(register_t) == 8, "register width");
_Static_assert(sizeof(vaddr_t) == 8 && sizeof(paddr_t) == 8, "VM types");
_Static_assert(sizeof(size_t) == 8 && sizeof(ssize_t) == 8, "sizes");
_Static_assert(sizeof(long double) == 16, "binary128 storage");
_Static_assert(__LDBL_MANT_DIG__ == 113, "binary128 mantissa");
_Static_assert(_BYTE_ORDER == _LITTLE_ENDIAN, "endianness");
_Static_assert(sizeof(label_t) == 12 * 8, "integer saved context");

int
probe_libkern(void)
{
    char buf[8];
    const unsigned char a[] = {0, 0x80, 0xff};
    const unsigned char b[] = {0, 0x80, 0xfe};
    if (strlen("OpenBSD") != 7 || strlen("") != 0)
        return 0;
    if (strcmp("a", "b") >= 0 || strcmp("b", "a") <= 0 ||
        strcmp("equal", "equal") != 0)
        return 0;
    if (memcmp(a, b, sizeof(a)) <= 0 || memcmp(a, b, 2) != 0)
        return 0;
    if (strlcpy(buf, "loongarch64", sizeof(buf)) != 11 ||
        strcmp(buf, "loongar") != 0)
        return 0;
    if (strlcpy(buf, "x", 1) != 1 || buf[0] != 0)
        return 0;
    if (htobe32(0x12345678U) != 0x78563412U ||
        be64toh(0x0123456789abcdefULL) != 0xefcdab8967452301ULL)
        return 0;
    return 1;
}
