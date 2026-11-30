/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <err.h>
#include <stdio.h>
#include <dlfcn.h>
extern volatile int shared_value;
extern int shared_function(int);
static _Thread_local volatile int local_tls = 123;
static int events;
void dynamic_event(int event) { events = events * 10 + event; }
int main(void) {
#ifdef PIE_CHECK
    printf("PIE_ADDRESS=%p\n", (void *)main);
#endif
    if (shared_value != 22 || shared_function(5) != 45 ||
        shared_function(5) != 46 || local_tls != 123)
        errx(1, "dynamic relocation/TLS/constructor check failed");
    void *handle = dlopen("/usr/lib/liblate.so.1.0", RTLD_NOW);
    if (!handle) errx(1, "dlopen: %s", dlerror());
    int (*function)(int) = (int (*)(int))dlsym(handle, "late_function");
    if (!function || function(37) != 42 || events != 1)
        errx(1, "dlsym/constructor check failed");
    if (dlclose(handle) || events != 12)
        errx(1, "dlclose/destructor check failed");
    puts("DYNAMIC_OK: release ld.so, shared symbol, PLT, constructor and TLS");
    return 0;
}
