/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <assert.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>

long lazy_arguments(long, long, long, long, long, long, long, long, long,
    long, long, double, double, double, double, double, double, double,
    double, double, double);

static pthread_barrier_t barrier;

static void *
worker(void *arg)
{
    long seed = (intptr_t)arg * 10000;
    int result = pthread_barrier_wait(&barrier);
    assert(result == 0 || result == PTHREAD_BARRIER_SERIAL_THREAD);
    for (int i = 0; i < 1000; i++, seed++) {
        assert(lazy_arguments(seed, seed, seed+1, seed+2, seed+3, seed+4,
            seed+5, seed+6, seed+7, seed+8, seed+9,
            seed+0.25, seed+1.25, seed+2.25, seed+3.25, seed+4.25,
            seed+5.25, seed+6.25, seed+7.25, seed+8.25, seed+9.25)
            == seed + 123);
    }
    return NULL;
}

int
main(void)
{
    pthread_t threads[8];
    assert(pthread_barrier_init(&barrier, NULL, 8) == 0);
    for (intptr_t i = 0; i < 8; i++)
        assert(pthread_create(&threads[i], NULL, worker, (void *)(i+1)) == 0);
    for (int i = 0; i < 8; i++)
        assert(pthread_join(threads[i], NULL) == 0);
    assert(pthread_barrier_destroy(&barrier) == 0);
    puts("LAZY_ABI_OK: integer/FP/stack arguments, threaded first calls, repeated calls");
    return 0;
}
