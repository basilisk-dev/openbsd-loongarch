/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <sys/user.h>
#include <uvm/uvm_extern.h>
#include <machine/fpu.h>

static struct proc processes[2];
static struct user users[2];
static struct vmspace vmspace;
static unsigned char stack[16384] __aligned(16);
static unsigned int trips;
static int passed;

static void
switch_child(void)
{
    volatile unsigned long canary = 0x123456789abcdef0UL;
    struct fpreg fp = {0};
    for (;;) {
        passed &= curcpu()->ci_curproc == &processes[1];
        passed &= curcpu()->ci_curpcb == &users[1].u_pcb;
        passed &= processes[1].p_stat == SONPROC;
        passed &= processes[1].p_cpu == curcpu();
        passed &= (unsigned long)&canary >= (unsigned long)stack;
        passed &= (unsigned long)&canary < (unsigned long)(stack + sizeof(stack));
        passed &= canary == 0x123456789abcdef0UL;
        passed &= csr_read(LA_CSR_EUEN) == 0;
        fpu_load(&processes[1]);
        fp.fp_f[31] = 0xfeed0000UL + trips;
        fp.fp_upper[31][0] = 0xbeef0000UL + trips;
        fp.fp_upper[31][2] = 0xcafe0000UL + trips;
        loongarch_fp_load(&fp);
        trips++;
        if (trips == 4) {
            cpu_switchto(NULL, &processes[0]);
            panic("discarded switch context resumed");
        }
        cpu_switchto(&processes[1], &processes[0]);
    }
}

int
probe_switch(void)
{
    struct cpu_info *ci = curcpu();
    struct proc *saved_proc = ci->ci_curproc;
    struct pcb *saved_pcb = ci->ci_curpcb;
    struct pmap *saved_pm = ci->ci_curpm;
    unsigned long saved_low = csr_read(LA_CSR_PGDL);
    unsigned long saved_asid = csr_read(LA_CSR_ASID);
    struct switchframe *sf = (void *)(stack + sizeof(stack) - SF_SIZE);
    volatile unsigned long canary = 0xabcddcba12344321UL;
    vmspace.vm_map.pmap = pmap_kernel();
    for (unsigned int i = 0; i < 2; i++) {
        processes[i].p_addr = &users[i];
        processes[i].p_vmspace = &vmspace;
    }
    sf->sf_ra = (register_t)switch_child;
    users[1].u_pcb.pcb_sp = (register_t)sf;
    ci->ci_curproc = &processes[0];
    ci->ci_curpcb = &users[0].u_pcb;
    passed = 1;
    for (unsigned int i = 0; i < 4; i++) {
        cpu_switchto(&processes[0], &processes[1]);
        passed &= trips == i + 1 && canary == 0xabcddcba12344321UL;
        passed &= ci->ci_curproc == &processes[0];
        passed &= ci->ci_curpcb == &users[0].u_pcb;
        passed &= ci->ci_fpuproc == NULL;
        passed &= csr_read(LA_CSR_EUEN) == 0;
        passed &= users[1].u_pcb.pcb_fpstate.fp_f[31] == 0xfeed0000UL + i;
        passed &= users[1].u_pcb.pcb_fpstate.fp_upper[31][0] == 0xbeef0000UL + i;
        passed &= users[1].u_pcb.pcb_fpstate.fp_upper[31][2] == 0xcafe0000UL + i;
        passed &= ci->ci_curpm == pmap_kernel() && csr_read(LA_CSR_PGDL) == 0;
    }
    ci->ci_curproc = saved_proc;
    ci->ci_curpcb = saved_pcb;
    ci->ci_curpm = saved_pm;
    csr_write(LA_CSR_PGDL, saved_low);
    csr_write(LA_CSR_ASID, saved_asid);
    pmap_update(pmap_kernel());
    return passed;
}
