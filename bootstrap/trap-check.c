/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <machine/frame.h>
#include <machine/loongarchreg.h>
#include <machine/cpufunc.h>
#include <machine/cpu.h>

extern volatile unsigned long probe_timer_count, probe_syscall_count;
volatile unsigned long probe_user_count, probe_priv_count, probe_nested_count;
volatile unsigned long probe_trap_failed;
unsigned long probe_kernel_sp;
extern char probe_user_stack[], probe_user_stack_top[];
extern void probe_user_return(void);
extern volatile unsigned long probe_copy_faults;
extern volatile unsigned long probe_cpu_intr_active;
extern volatile unsigned long probe_mmu_active, probe_mmu_faults, probe_mmu_nx;
extern volatile unsigned long probe_mmu_expect_nx;

extern volatile unsigned long probe_mapped_active, probe_mapped_code;
extern unsigned long probe_mapped_kernel_sp;
extern void probe_mapped_return(void);

extern int probe_protect_trap(struct trapframe *);
/* Test dispatch only; the production trap dispatcher is compiled separately. */
void
loongarch_trap(struct trapframe *tf)
{
    unsigned long code = (tf->tf_estat >> LA_ESTAT_ECODE_SHIFT) &
        LA_ESTAT_ECODE_MASK;
    int user = (tf->tf_prmd & LA_PRMD_PPLV) == 3;
    if (((unsigned long)tf & 15) != 0)
        probe_trap_failed = 1;
    if (code == 0 && probe_cpu_intr_active) {
        curcpu()->ci_idepth++;
        loongarch_cpu_intr(tf);
        curcpu()->ci_idepth--;
        return;
    }
    if (!user && probe_mmu_active) {
        if (probe_protect_trap(tf))
            return;
        if (code == LA_ECODE_PNX && probe_mmu_expect_nx) {
            probe_mmu_nx++;
            tf->tf_era = tf->tf_ra;
            tf->tf_a0 = -1;
            return;
        }
        if (loongarch_copyfault(tf)) {
            probe_mmu_faults++;
            return;
        }
    }
    if (!user && code == 8 && loongarch_copyfault(tf)) {
        probe_copy_faults++;
        return;
    }
    if (user && probe_mapped_active) {
        probe_mapped_code = code;
        if ((unsigned long)tf != probe_mapped_kernel_sp - TF_SIZE)
            probe_trap_failed = 1;
        if (code != LA_ECODE_SYS)
            tf->tf_a0 = -1;
        tf->tf_prmd = 0;
        tf->tf_era = (register_t)probe_mapped_return;
        tf->tf_sp = probe_mapped_kernel_sp;
        return;
    }
    if (user) {
        if (tf->tf_sp <= (register_t)probe_user_stack ||
            tf->tf_sp > (register_t)probe_user_stack_top ||
            (unsigned long)tf != probe_kernel_sp - TF_SIZE)
            probe_trap_failed = 1;
        if (code == LA_ECODE_IPE) {
            probe_priv_count++;
            tf->tf_era += 4;
            return;
        }
        if (code == LA_ECODE_SYS) {
            probe_user_count++;
            tf->tf_era += 4;
            if (tf->tf_a7 == 2) {
                tf->tf_prmd = 0;
                tf->tf_era = (register_t)probe_user_return;
                tf->tf_sp = probe_kernel_sp;
            }
            return;
        }
    } else if (code == LA_ECODE_SYS) {
        /* Exercise nested exceptions after the outer frame has been saved. */
        static int nested;
        if (!nested) {
            nested = 1;
            __asm__ volatile("syscall 0" ::: "memory");
            nested = 0;
            probe_syscall_count++;
        } else {
            probe_nested_count++;
        }
        tf->tf_era += 4;
        return;
    } else if (code == 0 && (tf->tf_estat & LA_ESTAT_TIMER)) {
        unsigned long clear = LA_TICLR_CLR;
        __asm__ volatile("csrwr %0, %1" : "+r"(clear) :
            "i"(LA_CSR_TICLR) : "memory");
        probe_timer_count++;
        return;
    }
    probe_trap_failed = 1;
    for (;;)
        __asm__ volatile("idle 0");
}

/* Probe-only observer, not MI userret/AST handling. Verify assembly routing. */
volatile unsigned long probe_user_returns;
void
loongarch_user_return(struct trapframe *tf)
{
    if ((tf->tf_prmd & LA_PRMD_PPLV) != 3 ||
        (csr_read(LA_CSR_CRMD) & LA_CRMD_PLV) != 0 ||
        ((unsigned long)tf & 15) != 0)
        probe_trap_failed = 1;
    probe_user_returns++;
    intr_disable();
}
