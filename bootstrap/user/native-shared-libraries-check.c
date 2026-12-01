/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <link.h>
#include <stdio.h>
#include <string.h>
#include <util.h>
#include <zlib.h>

#ifndef STATIC_CHECK
static int
loaded(struct dl_phdr_info *info, size_t size, void *arg)
{
    unsigned int *mask = arg;
    (void)size;
    if (!info->dlpi_name) return 0;
    if (strstr(info->dlpi_name, "/tmp/native-tools/usr/lib/libz.so."))
        *mask |= 1;
    if (strstr(info->dlpi_name, "/tmp/native-tools/usr/lib/libutil.so."))
        *mask |= 2;
    return 0;
}
#endif

int
main(void)
{
    const char input[] = "native OpenBSD compression: 123456789 123456789";
    unsigned char packed[256], restored[256];
    uLongf packed_size = sizeof(packed), restored_size = sizeof(restored);
    long long scaled;
    char formatted[FMT_SCALED_STRSIZE];
    char value[] = "2K";
    if (compress2(packed, &packed_size, (const Bytef *)input, sizeof(input), 9) != Z_OK ||
        uncompress(restored, &restored_size, packed, packed_size) != Z_OK ||
        restored_size != sizeof(input) || memcmp(input, restored, sizeof(input)))
        return 1;
    if (crc32(0, (const Bytef *)"123456789", 9) != 0xcbf43926UL)
        return 2;
    if (scan_scaled(value, &scaled) || scaled != 2048 ||
        fmt_scaled(scaled, formatted) || strcmp(formatted, "2.0K"))
        return 3;
#ifndef STATIC_CHECK
    unsigned int mask = 0;
    dl_iterate_phdr(loaded, &mask);
    if (mask != 3) return 4;
    puts("NATIVE_SHARED_LIBRARIES_OK: loaded native libz/libutil, compression, CRC and scaling");
#else
    puts("NATIVE_STATIC_LIBRARIES_OK: native libz/libutil linked into static PIE");
#endif
    return 0;
}
