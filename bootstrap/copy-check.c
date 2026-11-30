/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/pcb.h>
#include <machine/vmparam.h>

static struct pcb copy_pcb;
struct cpu_info probe_copy_cpu = { .ci_curpcb = &copy_pcb };
volatile unsigned long probe_copy_faults;

int
probe_copy_body(void)
{
    char src[40], dst[40];
    size_t done;
    uint32_t value = 0x89abcdef, word = 0;
    caddr_t outer = (caddr_t)0xfeed0000;
    const void *limit = (void *)VM_MAXUSER_ADDRESS;
    unsigned long mode, window;
    int ok;
    copy_pcb.pcb_onfault = outer;
    for (unsigned int i = 0; i < sizeof(src); i++) {
        src[i] = (char)(i + 1);
        dst[i] = 0x55;
    }
    if (copyin(src + 1, dst + 3, 17) ||
        memcmp(src + 1, dst + 3, 17) || dst[2] != 0x55 || dst[20] != 0x55)
        return 0;
    if (copyout(src, dst, sizeof(src)) || memcmp(src, dst, sizeof(src)))
        return 0;
    if (kcopy(src, dst, sizeof(src)) || copyin32(&value, &word) || word != value)
        return 0;
    if (copyin(limit, dst, 1) != EFAULT ||
        copyout(src, (void *)limit, 1) != EFAULT ||
        copyin((void *)(VM_MAXUSER_ADDRESS - 1), dst, 2) != EFAULT ||
        copyout(src, (void *)-8UL, 16) != EFAULT ||
        copyin(src, dst, (size_t)-1) != EFAULT ||
        copyin32((void *)((vaddr_t)&value + 1), &word) != EFAULT ||
        copyin(limit, dst, 0) || copyout(src, (void *)limit, 0) ||
        kcopy((void *)-1UL, (void *)-1UL, 0))
        return 0;
    if (copyinstr("hello", dst, sizeof(dst), &done) || done != 6 ||
        strcmp(dst, "hello") || copyoutstr("", dst, 1, &done) || done != 1)
        return 0;
    if (copyinstr("abc", dst, 3, &done) != ENAMETOOLONG || done != 3 ||
        copyoutstr("abc", dst, 0, &done) != ENAMETOOLONG || done != 0 ||
        copyinstr(limit, dst, sizeof(dst), &done) != EFAULT || done != 0 ||
        copyoutstr("x", (void *)limit, 2, &done) != EFAULT || done != 0 ||
        copyinstr("x", dst, 2, NULL) || copy_pcb.pcb_onfault != outer)
        return 0;

    /* Low addresses retain a direct window. An unmatched noncanonical VA
     * produces ADEM, exercising hardware exception recovery rather than a
     * synthetic return code. This is not a page-table or demand-paging test.
     */
    mode = csr_read(LA_CSR_CRMD);
    window = csr_read(LA_CSR_DMW0);
    csr_write(LA_CSR_DMW0, 0x11); /* VSEG=0, MAT=CC, PLV0 */
    csr_write(LA_CSR_CRMD, (mode & ~(LA_CRMD_DA | LA_CRMD_IE)) |
        LA_CRMD_PG | 0xa0);
    void *bad = (void *)0x1000000000000000UL;
    ok = kcopy(bad, dst, 1) == EFAULT && copy_pcb.pcb_onfault == outer;
    ok &= kcopy(src, bad, 1) == EFAULT && copy_pcb.pcb_onfault == outer;
    ok &= copyin(src, bad, 1) == EFAULT && copy_pcb.pcb_onfault == outer;
    ok &= copyout(bad, dst, 1) == EFAULT && copy_pcb.pcb_onfault == outer;
    ok &= copyin32(&value, bad) == EFAULT && copy_pcb.pcb_onfault == outer;
    ok &= copyinstr("x", bad, 2, &done) == EFAULT && done == 0;
    ok &= copyoutstr(bad, dst, 2, &done) == EFAULT && done == 0;
    csr_write(LA_CSR_CRMD, mode);
    csr_write(LA_CSR_DMW0, window);
    return ok && probe_copy_faults == 7 && copy_pcb.pcb_onfault == outer;
}
