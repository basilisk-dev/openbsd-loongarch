#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
set -eu
CC=${CC:-cc}
CXX=${CXX:-c++}
: "${CXX_RUNTIME_DIR:?}"
work=$(mktemp -d /tmp/cxx-dlopen.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
cat > plugin.cpp <<'SOURCE_END'
#include <atomic>
#include <stdexcept>
#include <string>
static std::atomic<int> destroyed(0);
struct State {
    std::string value = "initial";
    ~State() { ++destroyed; }
};
extern "C" int probe(const char *expected, const char *replacement)
{
    static thread_local State state;
    if (state.value != expected) return 1;
    state.value = replacement;
    try { throw std::runtime_error(state.value); }
    catch (const std::exception &e) {
        return std::string(e.what()) != replacement;
    }
    return 2;
}
extern "C" int destructors(void) { return destroyed.load(); }
SOURCE_END
"$CXX" -O2 -std=c++17 -fPIC -shared plugin.cpp -L"$CXX_RUNTIME_DIR" -o plugin.so
cat > main.c <<'SOURCE_END'
#include <assert.h>
#include <dlfcn.h>
#include <pthread.h>
#include <stdio.h>
static pthread_barrier_t ready, loaded, changed;
static int (*probe)(const char *, const char *);
static void *worker(void *arg)
{
    const char *value = arg;
    pthread_barrier_wait(&ready);
    pthread_barrier_wait(&loaded);
    assert(probe("initial", value) == 0);
    pthread_barrier_wait(&changed);
    assert(probe(value, "finished") == 0);
    return NULL;
}
int main(void)
{
    pthread_t a, b;
    assert(pthread_barrier_init(&ready, NULL, 3) == 0);
    assert(pthread_barrier_init(&loaded, NULL, 3) == 0);
    assert(pthread_barrier_init(&changed, NULL, 2) == 0);
    assert(pthread_create(&a, NULL, worker, "first") == 0);
    assert(pthread_create(&b, NULL, worker, "second") == 0);
    pthread_barrier_wait(&ready);
    void *handle = dlopen("./plugin.so", RTLD_NOW | RTLD_LOCAL);
    if (!handle) { fprintf(stderr, "%s\n", dlerror()); return 1; }
    probe = (int (*)(const char *, const char *))dlsym(handle, "probe");
    int (*destructors)(void) = (int (*)(void))dlsym(handle, "destructors");
    assert(probe != NULL && destructors != NULL);
    assert(destructors() == 0);
    pthread_barrier_wait(&loaded);
    assert(pthread_join(a, NULL) == 0);
    assert(pthread_join(b, NULL) == 0);
    assert(destructors() == 2);
    assert(dlclose(handle) == 0);
    assert(pthread_barrier_destroy(&ready) == 0);
    assert(pthread_barrier_destroy(&loaded) == 0);
    assert(pthread_barrier_destroy(&changed) == 0);
    puts("CXX_DLOPEN_OK: late C++ runtime load, exceptions, isolated TLS and destructors");
    return 0;
}
SOURCE_END
"$CC" -O2 -Wall -Wextra -Werror -pthread main.c -o check
LD_LIBRARY_PATH="$CXX_RUNTIME_DIR" ./check
# Exercise the ordinary shared and static C++ runtime entry paths as well.
# The plugin test above intentionally used a pure C host to avoid preloading
# libc++abi; these executables additionally cover std::thread startup/join.
cat > linked.cpp <<'SOURCE_END'
#include <atomic>
#include <cassert>
#include <cstdio>
#include <thread>
extern "C" int probe(const char *, const char *);
extern "C" int destructors(void);
static std::atomic<int> changed(0);
static void worker(const char *value)
{
    assert(probe("initial", value) == 0);
    ++changed;
    while (changed.load() != 2) std::this_thread::yield();
    assert(probe(value, "finished") == 0);
}
int main()
{
    std::thread a(worker, "first"), b(worker, "second");
    a.join();
    b.join();
    assert(destructors() == 2);
    std::puts("CXX_LINKED_OK: std::thread, exceptions, isolated TLS and destructors");
}
SOURCE_END
"$CXX" -O2 -std=c++17 -pthread plugin.cpp linked.cpp -L"$CXX_RUNTIME_DIR" -o linked
LD_LIBRARY_PATH="$CXX_RUNTIME_DIR" ./linked
"$CXX" -O2 -std=c++17 -pthread -static plugin.cpp linked.cpp \
    -L"$CXX_RUNTIME_DIR" -o linked-static
./linked-static
