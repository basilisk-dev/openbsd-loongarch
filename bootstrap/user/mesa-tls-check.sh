#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
set -eu
CC=${CC:-cc}
CXX=${CXX:-c++}
test "$(machine -a)" = loongarch64
work=$(mktemp -d /tmp/mesa-tls.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
cat > c.c <<'SOURCE_END'
static _Thread_local int value = 17;
__attribute__((visibility("default"))) int *c_tls(void) { return &value; }
SOURCE_END
cat > cxx.cpp <<'SOURCE_END'
static thread_local int value = 23;
extern "C" __attribute__((visibility("default"))) int *cxx_tls(void) { return &value; }
SOURCE_END
# Reproduce the failing Mesa recipe: default PIE .o archived into a DSO.
"$CC" -O2 -fno-emulated-tls -ftls-model=initial-exec -fvisibility=hidden -c c.c -o pie.o
if "$CC" -shared pie.o -o invalid.so > rejected.log 2>&1; then
    echo 'unexpected acceptance of default-PIE TLS in a DSO'; exit 1
fi
grep 'R_LARCH_TLS_LE_' rejected.log
# Default compilation must use OpenBSD emulated TLS, including non-PIC
# archive objects as used by Mesa, and permit post-startup dlopen.
"$CC" -O2 -fvisibility=hidden -c c.c -o c.o
"$CXX" -O2 -fvisibility=hidden -c cxx.cpp -o cxx.o
ar cr libcheck.a c.o cxx.o
# These C-ABI functions need only compiler-rt; isolate them from libc++abi,
# whose retained native-TLS build needs a separate emulated-TLS rebuild.
"$CC" -shared -Wl,--whole-archive libcheck.a -Wl,--no-whole-archive -o libcheck.so
cat > main.c <<'SOURCE_END'
#include <assert.h>
#include <dlfcn.h>
#include <pthread.h>
#include <stdio.h>
static int *(*c_tls)(void), *(*cxx_tls)(void);
static pthread_barrier_t ready, loaded;
static void *worker(void *arg)
{
    (void)arg;
    pthread_barrier_wait(&ready);
    pthread_barrier_wait(&loaded);
    assert(*c_tls() == 17 && *cxx_tls() == 23);
    *c_tls() = 31;
    *cxx_tls() = 37;
    return NULL;
}
int main(void)
{
    pthread_t thread;
    assert(pthread_barrier_init(&ready, NULL, 2) == 0);
    assert(pthread_barrier_init(&loaded, NULL, 2) == 0);
    assert(pthread_create(&thread, NULL, worker, NULL) == 0);
    pthread_barrier_wait(&ready);
    void *handle = dlopen("./libcheck.so", RTLD_NOW | RTLD_LOCAL);
    if (!handle) { fprintf(stderr, "%s\n", dlerror()); return 1; }
    c_tls = (int *(*)(void))dlsym(handle, "c_tls");
    cxx_tls = (int *(*)(void))dlsym(handle, "cxx_tls");
    assert(c_tls != NULL && cxx_tls != NULL);
    assert(*c_tls() == 17 && *cxx_tls() == 23);
    *c_tls() = 41;
    *cxx_tls() = 43;
    pthread_barrier_wait(&loaded);
    assert(pthread_join(thread, NULL) == 0);
    assert(*c_tls() == 41 && *cxx_tls() == 43);
    assert(pthread_barrier_destroy(&ready) == 0);
    assert(pthread_barrier_destroy(&loaded) == 0);
    assert(dlclose(handle) == 0);
    puts("MESA_TLS_OK: emulated C/C++ TLS, dlopen after thread creation, isolated TLS");
    return 0;
}
SOURCE_END
"$CC" -O2 -Wall -Wextra -Werror -pthread main.c -o check
./check
