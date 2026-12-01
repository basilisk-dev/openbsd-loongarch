/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <pthread.h>
#include <sys/wait.h>
#include <unistd.h>
#include <errno.h>
#include <ieeefp.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sched.h>
#include <err.h>
#ifdef NATIVE_SHARED_CHECK
#include <link.h>
#include <string.h>
static int
loaded(struct dl_phdr_info *info, size_t size, void *arg)
{
    (void)size;
    if (info->dlpi_name &&
        strstr(info->dlpi_name, "/tmp/native-tools/usr/lib/libpthread.so."))
        *(int *)arg = 1;
    return 0;
}
#endif
#define REQUIRE(x) do { if (!(x)) errx(1, "line %d: %s", __LINE__, #x); } while (0)
#define THREADS 4
#define ITERATIONS 1000
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t changed = PTHREAD_COND_INITIALIZER;
static pthread_key_t key;
static int ready, start, counter, destroyed;
static _Thread_local volatile int private_value = 123;
extern int shared_function(int);
static void
cleanup(void *value)
{
    REQUIRE((uintptr_t)value >= 1 && (uintptr_t)value <= THREADS);
    REQUIRE(pthread_mutex_lock(&lock) == 0);
    destroyed++;
    REQUIRE(pthread_mutex_unlock(&lock) == 0);
}
static void *
worker(void *arg)
{
    int id = (uintptr_t)arg;
    REQUIRE(private_value == 123);
    private_value = id;
    REQUIRE(shared_function(5) == 45);
    REQUIRE(pthread_setspecific(key, arg) == 0);
    REQUIRE(fpgetround() == FP_RN);
    fpsetround((fp_rnd)(id % 4));
    errno = 100 + id;
    REQUIRE(pthread_mutex_lock(&lock) == 0);
    ready++;
    REQUIRE(pthread_cond_broadcast(&changed) == 0);
    while (!start) REQUIRE(pthread_cond_wait(&changed, &lock) == 0);
    REQUIRE(pthread_mutex_unlock(&lock) == 0);
    for (int i = 0; i < ITERATIONS; i++) {
        REQUIRE(pthread_mutex_lock(&lock) == 0);
        counter++;
        REQUIRE(pthread_mutex_unlock(&lock) == 0);
        REQUIRE(sched_yield() == 0);
        REQUIRE(private_value == id && errno == 100 + id);
        REQUIRE(fpgetround() == (fp_rnd)(id % 4));
    }
    REQUIRE(shared_function(5) == 46);
    REQUIRE(pthread_getspecific(key) == arg);
    return (void *)(uintptr_t)(id + 10);
}
static int cancel_pipe[2], cancel_ready, cancel_cleanup, fork_state;
static void mark_cancel(void *arg) { (void)arg; cancel_cleanup = 1; }
static void *cancellable(void *arg)
{
    (void)arg;
    char byte;
    REQUIRE(pthread_setspecific(key, (void *)(uintptr_t)1) == 0);
    pthread_cleanup_push(mark_cancel, NULL);
    REQUIRE(pthread_mutex_lock(&lock) == 0);
    cancel_ready = 1;
    REQUIRE(pthread_cond_broadcast(&changed) == 0);
    REQUIRE(pthread_mutex_unlock(&lock) == 0);
    (void)read(cancel_pipe[0], &byte, 1);
    pthread_cleanup_pop(0);
    return NULL;
}
static void before_fork(void) { fork_state = 1; }
static void parent_fork(void) { fork_state = fork_state * 10 + 2; }
static void child_fork(void) { fork_state = fork_state * 10 + 3; }
static void *after_fork(void *arg)
{
    (void)arg;
    REQUIRE(private_value == 123 && shared_function(5) == 45);
    return (void *)(uintptr_t)42;
}
int
main(void)
{
#ifdef NATIVE_SHARED_CHECK
    int found = 0;
    dl_iterate_phdr(loaded, &found);
    REQUIRE(found);
    puts("NATIVE_PTHREAD_LOADED_OK: native shared pthread library");
#endif
    pthread_t threads[THREADS];
    fpsetround(FP_RN);
    REQUIRE(pthread_key_create(&key, cleanup) == 0);
    for (int i = 0; i < THREADS; i++)
        REQUIRE(pthread_create(&threads[i], NULL, worker, (void *)(uintptr_t)(i+1)) == 0);
    REQUIRE(pthread_mutex_lock(&lock) == 0);
    while (ready != THREADS) REQUIRE(pthread_cond_wait(&changed, &lock) == 0);
    start = 1;
    REQUIRE(pthread_cond_broadcast(&changed) == 0);
    REQUIRE(pthread_mutex_unlock(&lock) == 0);
    for (int i = 0; i < THREADS; i++) {
        void *result;
        REQUIRE(pthread_join(threads[i], &result) == 0);
        REQUIRE((uintptr_t)result == (uintptr_t)(i + 11));
    }
    REQUIRE(counter == THREADS * ITERATIONS && destroyed == THREADS);
    REQUIRE(private_value == 123 && fpgetround() == FP_RN);
    REQUIRE(shared_function(5) == 45);
    pthread_t cancelled;
    void *cancel_result;
    REQUIRE(pipe(cancel_pipe) == 0);
    REQUIRE(pthread_create(&cancelled, NULL, cancellable, NULL) == 0);
    REQUIRE(pthread_mutex_lock(&lock) == 0);
    while (!cancel_ready) REQUIRE(pthread_cond_wait(&changed, &lock) == 0);
    REQUIRE(pthread_mutex_unlock(&lock) == 0);
    REQUIRE(pthread_cancel(cancelled) == 0);
    REQUIRE(pthread_join(cancelled, &cancel_result) == 0);
    REQUIRE(cancel_result == PTHREAD_CANCELED && cancel_cleanup == 1);
    REQUIRE(destroyed == THREADS + 1);
    close(cancel_pipe[0]);
    close(cancel_pipe[1]);
    REQUIRE(pthread_atfork(before_fork, parent_fork, child_fork) == 0);
    pid_t child = fork();
    REQUIRE(child != -1);
    if (child == 0) {
        pthread_t new_thread;
        void *result;
        REQUIRE(fork_state == 13 && private_value == 123);
        REQUIRE(pthread_create(&new_thread, NULL, after_fork, NULL) == 0);
        REQUIRE(pthread_join(new_thread, &result) == 0 && (uintptr_t)result == 42);
        _exit(37);
    }
    int status;
    REQUIRE(fork_state == 12);
    REQUIRE(waitpid(child, &status, 0) == child && WIFEXITED(status) && WEXITSTATUS(status) == 37);
    REQUIRE(pthread_key_delete(key) == 0);
    REQUIRE(pthread_cond_destroy(&changed) == 0);
    REQUIRE(pthread_mutex_destroy(&lock) == 0);
    puts("PTHREAD_OK: create/join, mutex/cond, TLS, errno, FP, destructors, cancellation and fork");
    return 0;
}
