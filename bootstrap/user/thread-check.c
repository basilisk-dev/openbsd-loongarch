/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/mman.h>
#include <sys/unistd.h>
#include <errno.h>
#include <ieeefp.h>
#include <sched.h>
#include <signal.h>
#include <stdint.h>
#include <tib.h>
#include <unistd.h>
static struct tib child_tib;
static pid_t child_tid;
static unsigned char *stack;
static int result;
static int token;
extern void thread_test_entry(void *);
void
thread_test_body(void *arg)
{
    volatile int local = 0;
    int value = 1;
    if (arg != &token || TCB_GET() != TIB_TO_TCB(&child_tib) ||
        getpid() != 1 || getthrid() != child_tid)
        value = 2;
    if ((uintptr_t)&local < (uintptr_t)stack ||
        (uintptr_t)&local >= (uintptr_t)stack + 65536)
        value = 3;
    if (close(-1) != -1 || errno != EBADF)
        value = 4;
    fpsetround(FP_RM);
    __atomic_store_n(&result, value, __ATOMIC_RELEASE);
}
int
check_threads(void)
{
    stack = mmap(0, 65536, PROT_READ | PROT_WRITE,
        MAP_PRIVATE | MAP_ANON | MAP_STACK, -1, 0);
    if (stack == MAP_FAILED)
        return 80;
    TIB_INIT(&child_tib, 0, 0);
    struct __tfork params = {
        .tf_tcb = TIB_TO_TCB(&child_tib),
        .tf_tid = &child_tid, .tf_stack = stack + 65536
    };
    if (__tfork_thread(&params, 0, thread_test_entry, &token) != -1 || errno != EINVAL)
        return 81;
    fp_rnd rounding = fpgetround();
    void *parent_tcb = TCB_GET();
    errno = EDOM;
    pid_t tid = __tfork_thread(&params, sizeof(params), thread_test_entry, &token);
    if (tid < 0 || tid != child_tid)
        return 82;
    int i;
    for (i = 0; i < 10000; i++) {
        if (thrkill(tid, 0, params.tf_tcb) == -1) {
            if (errno != ESRCH)
                return 83;
            break;
        }
        if (errno != EDOM)
            return 84;
        sched_yield();
    }
    if (i == 10000 || __atomic_load_n(&result, __ATOMIC_ACQUIRE) != 1)
        return 85;
    if (TCB_GET() != parent_tcb || fpgetround() != rounding)
        return 86;
    if (munmap(stack, 65536))
        return 87;
    return 0;
}
