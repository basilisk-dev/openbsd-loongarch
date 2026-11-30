/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_PCB_H_
#define _MACHINE_PCB_H_
#include <machine/reg.h>
struct trapframe;

struct pcb {
    unsigned int pcb_flags;
#define PCB_FPU 0x01
    struct trapframe *pcb_tf;
    register_t pcb_sp;
    caddr_t pcb_onfault;
    struct fpreg pcb_fpstate;
};
#endif
