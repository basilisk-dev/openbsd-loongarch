/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/syscall.h>

int
probe_syscall_result(void)
{
    struct trapframe tf, original, expected;
    register_t rval[2] = {0x123456789abcdef0UL, 0x55667788};
    int ok;
    memset(&original, 0xa5, sizeof(original));
    original.tf_era = 0x40004;
    original.tf_prmd = LA_PRMD_PPLV | LA_PRMD_PIE;
    tf = expected = original;
    expected.tf_a0 = rval[0];
    expected.tf_a1 = rval[1];
    expected.tf_r[LA_SYSCALL_REG] = 0;
    loongarch_syscall_result(&tf, 0, rval);
    ok = memcmp(&tf, &expected, sizeof(tf)) == 0;
    tf = expected = original;
    expected.tf_a0 = EINVAL;
    expected.tf_r[LA_SYSCALL_REG] = 1;
    loongarch_syscall_result(&tf, EINVAL, rval);
    ok &= memcmp(&tf, &expected, sizeof(tf)) == 0;
    tf = expected = original;
    expected.tf_era -= 4;
    loongarch_syscall_result(&tf, ERESTART, rval);
    ok &= memcmp(&tf, &expected, sizeof(tf)) == 0;
    tf = original;
    loongarch_syscall_result(&tf, EJUSTRETURN, rval);
    ok &= memcmp(&tf, &original, sizeof(tf)) == 0;
    return ok;
}
