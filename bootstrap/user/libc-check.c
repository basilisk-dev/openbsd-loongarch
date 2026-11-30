/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* C ABI and libc syscall assembly integration; not a replacement init. */
#include <sys/reboot.h>
#include <errno.h>
#include <float.h>
#include <ieeefp.h>
#include <math.h>
#include <stdint.h>
#include <fcntl.h>
#include <stddef.h>
#include <string.h>
#include <tib.h>
#include <unistd.h>

_Static_assert(offsetof(struct tib, tib_errno) - (long)_TIBO_TCB == -28,
    "syscall errno offset");
_Static_assert(_TIBO_TCB == sizeof(struct tib), "TLS starts at TP");
static struct tib tib;
static const char expected[] =
    "OpenBSD LoongArch root-mount fixture; no userland is installed.\n";

static int
check_floating_point(void)
{
    static const int rounds[] = { 1, 0, 2, 3 };
    fp_rnd original = fpgetround();
    fp_except mask = fpgetmask(), sticky = fpgetsticky();
    fpsetmask(0);
    for (int mode = 0; mode < 4; mode++) {
        fpsetround(mode);
        double positive, negative;
        static const double pos[] = { 2, 1, 2, 1 };
        static const double neg[] = { -2, -1, -1, -2 };
        __asm volatile("frint.d %0, %1" : "=f"(positive) : "f"(1.5));
        __asm volatile("frint.d %0, %1" : "=f"(negative) : "f"(-1.5));
        if (positive != pos[mode] || negative != neg[mode])
            return 33;
        if (fpgetround() != mode || FLT_ROUNDS != rounds[mode])
            return 28;
    }
    fpsetsticky(sticky);
    if (fpsetsticky(FP_X_DZ | FP_X_IMP) != sticky ||
        fpgetsticky() != (FP_X_DZ | FP_X_IMP))
        return 29;
    if (fpsetmask(FP_X_INV) != 0 || fpgetmask() != FP_X_INV)
        return 30;
    fpsetmask(0);
    fpsetsticky(sticky);
    fpsetround(original);
    fpsetmask(mask);
    volatile double input = -3.5;
    if (fabs(input) != 3.5)
        return 31;
    union { long double fp; uint64_t words[2]; } q;
    _Static_assert(sizeof(long double) == 16 && LDBL_MANT_DIG == 113,
        "binary128 long double ABI");
    q.words[0] = 0;
    q.words[1] = 0xbfff000000000000ULL; /* -1 in binary128 */
    q.fp = fabsl(q.fp);
    if (q.words[0] != 0 || q.words[1] != 0x3fff000000000000ULL)
        return 32;
    return 0;
}

extern int check_signals(void);
extern int check_heap(void);
extern int check_processes(void);
extern int check_jumps(void);
extern int check_threads(void);

int
main(void)
{
    char buf[128];
    int fd;
    TIB_INIT(&tib, NULL, NULL);
    TCB_SET(TIB_TO_TCB(&tib));
    if (TCB_GET() != TIB_TO_TCB(&tib) || getpid() != 1)
        return 20;
    if (close(-1) != -1 || errno != EBADF || &errno != &tib.tib_errno)
        return 21;
    if ((fd = open("/etc/port-status", O_RDONLY)) < 0)
        return 22;
    if (read(fd, buf, sizeof(buf)) != sizeof(expected) - 1)
        return 23;
    for (size_t i = 0; i < sizeof(expected) - 1; i++)
        if (buf[i] != expected[i])
            return 24;
    buf[sizeof(expected) - 1] = 0;
    if (strlen(buf) != sizeof(expected) - 1)
        return 27;
    if (close(fd) != 0)
        return 25;
    int fp_result = check_floating_point();
    if (fp_result != 0)
        return fp_result;
    int signal_result = check_signals();
    if (signal_result != 0)
        return signal_result;
    int heap_result = check_heap();
    if (heap_result != 0)
        return heap_result;
    int process_result = check_processes();
    if (process_result != 0)
        return process_result;
    int jump_result = check_jumps();
    if (jump_result != 0)
        return jump_result;
    int thread_result = check_threads();
    if (thread_result != 0)
        return thread_result;
    extern int check_profiling(void);
    int profile_result = check_profiling();
    if (profile_result != 0)
        return profile_result;
    reboot(RB_HALT | RB_POWERDOWN);
    return 26;
}
