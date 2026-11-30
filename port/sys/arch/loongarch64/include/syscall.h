/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_SYSCALL_H_
#define _MACHINE_SYSCALL_H_
/* Port syscall ABI: t0 is number on entry and error flag on return.
 * a0..a7 carry up to eight arguments; a0/a1 carry return values.
 * The trap instruction is "syscall 0" and occupies four bytes.
 */
#define LA_SYSCALL_REG 12
#define LA_SYSCALL_NARGS 8
#define LA_SYSCALL_INSN_SIZE 4
#ifdef _KERNEL
#include <sys/errno.h>
#include <machine/frame.h>
void loongarch_syscall(struct trapframe *);

/* frame PC has already advanced past the trapping instruction. */
static __inline void
loongarch_syscall_result(struct trapframe *tf, int error, const register_t rval[2])
{
    switch (error) {
    case 0:
        tf->tf_a0 = rval[0];
        tf->tf_a1 = rval[1];
        tf->tf_r[LA_SYSCALL_REG] = 0;
        break;
    case ERESTART:
        tf->tf_era -= LA_SYSCALL_INSN_SIZE;
        break;
    case EJUSTRETURN:
        break;
    default:
        tf->tf_a0 = error;
        tf->tf_r[LA_SYSCALL_REG] = 1;
        break;
    }
}
#endif
#endif
