/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <algorithm>
#include <atomic>
#include <thread>
#include <cstdio>
#include <stdexcept>
#include <string>
#include <vector>
#include <typeinfo>
#include <cstdlib>
static int destroyed;
static std::atomic<int> caught{0}, tls_destroyed{0};
struct thread_state { int value = 7; ~thread_state() { ++tls_destroyed; } };
static thread_local thread_state state;
static void worker(int id)
{
    if (state.value != 7) std::abort();
    state.value = id;
    for (int i = 0; i < 100; ++i) {
        try { throw id; }
        catch (int value) {
            if (value != id || state.value != id) std::abort();
            ++caught;
        }
    }
}
struct guard { ~guard() { ++destroyed; } };
struct base { virtual ~base() {} };
struct derived : base { int value = 42; };
__attribute__((noinline)) static void raise_exception()
{
    guard cleanup;
    throw std::runtime_error("LoongArch exception");
}
#ifdef SHARED_CXX_CHECK
#include <link.h>
#include <cstring>
static int loaded(struct dl_phdr_info *info, size_t, void *arg)
{
    auto *found = static_cast<unsigned *>(arg);
    if (info->dlpi_name) {
        if (std::strstr(info->dlpi_name, "/usr/lib/libc++.so.")) *found |= 1;
        if (std::strstr(info->dlpi_name, "/usr/lib/libc++abi.so.")) *found |= 2;
    }
    return 0;
}
#endif
int main()
{
#ifdef SHARED_CXX_CHECK
    unsigned found = 0;
    dl_iterate_phdr(loaded, &found);
    if (found != 3) return 7;
    std::puts("CXX_SHARED_OK: shared libc++ and libc++abi loaded");
#endif
    std::vector<std::string> words = {"port", "OpenBSD", "LoongArch"};
    std::sort(words.begin(), words.end());
    if (words[0] != "LoongArch" || words[2] != "port") return 1;
    try { raise_exception(); return 2; }
    catch (const std::runtime_error& error) {
        if (std::string(error.what()) != "LoongArch exception" || destroyed != 1) return 3;
    }
    derived object;
    base *ptr = &object;
    if (!dynamic_cast<derived *>(ptr) || typeid(*ptr) != typeid(derived)) return 4;
    try { (void)std::vector<int>().at(1); return 5; }
    catch (const std::out_of_range&) {}
    std::thread first(worker, 11), second(worker, 22);
    first.join(); second.join();
    if (caught != 200 || tls_destroyed != 2) return 6;
    std::puts("CXX_THREADS_OK: concurrent exceptions and thread-local destructors");
    std::puts("CXX_OK: containers, RTTI, exceptions and unwinding destructors");
    return 0;
}
