/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <machine/pcb.h>

/* Invoke only after VM fault resolution has failed, never instead of it. */
int
loongarch_copyfault(struct trapframe *tf)
{
    unsigned int code = (tf->tf_estat >> LA_ESTAT_ECODE_SHIFT) &
        LA_ESTAT_ECODE_MASK;
    unsigned int subcode = (tf->tf_estat >> LA_ESTAT_ESUBCODE_SHIFT) &
        LA_ESTAT_ESUBCODE_MASK;
    struct cpu_info *ci;
    struct pcb *pcb;
    if ((tf->tf_prmd & LA_PRMD_PPLV) != 0)
        return 0;
    switch (code) {
    case LA_ECODE_PIL:
    case LA_ECODE_PIS:
    case LA_ECODE_PME:
    case LA_ECODE_PNR:
    case LA_ECODE_PPI:
    case LA_ECODE_ALE:
        break;
    case LA_ECODE_ADE:
        if (subcode != LA_ESUBCODE_ADEM)
            return 0;
        break;
    default:
        return 0;
    }
    ci = curcpu();
    if (ci == NULL)
        return 0;
    pcb = ci->ci_curpcb;
    if (pcb == NULL || pcb->pcb_onfault == NULL)
        return 0;
    tf->tf_era = (register_t)pcb->pcb_onfault;
    return 1;
}
