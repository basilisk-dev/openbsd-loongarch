/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <setjmp.h>
#include <signal.h>
#include <ieeefp.h>
extern int check_jump_registers(void);
static int blocked(void)
{
    sigset_t mask;
    if (sigprocmask(SIG_BLOCK, 0, &mask))
        return -1;
    return sigismember(&mask, SIGUSR2);
}
int
check_jumps(void)
{
    jmp_buf plain;
    sigjmp_buf sig;
    sigset_t original, mask, empty;
    sigemptyset(&empty);
    sigemptyset(&mask);
    sigaddset(&mask, SIGUSR2);
    if (sigprocmask(SIG_BLOCK, &mask, &original))
        return 70;
    fp_rnd rounding = fpgetround();
    fpsetround(FP_RP);
    int result = setjmp(plain);
    if (result == 0) {
        fpsetround(FP_RM);
        sigprocmask(SIG_SETMASK, &empty, 0);
        longjmp(plain, 17);
    }
    if (result != 17 || blocked() != 1 || fpgetround() != FP_RP)
        return 71;
    result = _setjmp(plain);
    if (result == 0) {
        sigprocmask(SIG_SETMASK, &empty, 0);
        _longjmp(plain, 0);
    }
    if (result != 1 || blocked() != 0)
        return 72;
    sigprocmask(SIG_BLOCK, &mask, 0);
    result = sigsetjmp(sig, 0);
    if (result == 0) {
        sigprocmask(SIG_SETMASK, &empty, 0);
        siglongjmp(sig, 7);
    }
    if (result != 7 || blocked() != 0)
        return 73;
    sigprocmask(SIG_BLOCK, &mask, 0);
    result = sigsetjmp(sig, 1);
    if (result == 0) {
        sigprocmask(SIG_SETMASK, &empty, 0);
        siglongjmp(sig, -5);
    }
    if (result != -5 || blocked() != 1)
        return 74;
    fpsetround(rounding);
    if (sigprocmask(SIG_SETMASK, &original, 0))
        return 75;
    return check_jump_registers();
}
