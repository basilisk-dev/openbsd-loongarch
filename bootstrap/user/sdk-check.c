/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/utsname.h>
#include <err.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
static _Thread_local volatile int tls = 7;
static int initialized;
__attribute__((constructor)) static void init(void) { initialized = tls; }
__attribute__((noinline)) static void format(char *out, const char *machine)
{
    char local[128];
    snprintf(local, sizeof(local), "SDK:%s:%d", machine, initialized);
    strcpy(out, local);
}
int main(void)
{
    struct utsname name;
    char result[128];
    volatile long double a = 1.25L, b = 2.5L;
    volatile double value = 9.0;
    if (uname(&name) || strcmp(name.machine, "loongarch64"))
        errx(1, "machine identity");
    format(result, name.machine);
    if (strcmp(result, "SDK:loongarch64:7") || a*b != 3.125L || sqrt(value) != 3.0)
        errx(1, "runtime or ABI mismatch");
    tls = 19;
    if (tls != 19) errx(1, "native TLS write");
    puts("SDK_OK: Clang driver link, libc/libm, binary128, constructors and native TLS");
    return 0;
}
