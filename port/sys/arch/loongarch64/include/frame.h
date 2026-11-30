/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_FRAME_H_
#define _MACHINE_FRAME_H_

#define SF_RA 0
#define SF_FP 8
#define SF_S(n) (16 + (n) * 8)
#define SF_SIZE 96

#define TF_R(n)  ((n) * 8)
#define TF_ERA   256
#define TF_PRMD  264
#define TF_ESTAT 272
#define TF_BADV  280
#define TF_SIZE  288

#ifndef _LOCORE
#include <sys/types.h>
#include <sys/signal.h>

struct sigframe {
    struct sigcontext sf_sc;
    siginfo_t sf_si;
};

struct switchframe {
    register_t sf_ra;
    register_t sf_fp;
    register_t sf_s[9];
    register_t sf_pad;
};
_Static_assert(sizeof(struct switchframe) == SF_SIZE, "switchframe size");
_Static_assert(__builtin_offsetof(struct switchframe, sf_s) == SF_S(0),
    "switchframe register offset");

/* Hardware register numbers, including a zero slot for debugger indexing. */
struct trapframe {
    register_t tf_r[32];
    register_t tf_era;
    register_t tf_prmd;
    register_t tf_estat;
    register_t tf_badv;
};
typedef struct trapframe trapframe_t;
#define clockframe trapframe
#define tf_ra tf_r[1]
#define tf_tp tf_r[2]
#define tf_sp tf_r[3]
#define tf_a0 tf_r[4]
#define tf_a1 tf_r[5]
#define tf_a7 tf_r[11]
#define tf_fp tf_r[22]

_Static_assert(sizeof(struct trapframe) == TF_SIZE, "trap frame size");
_Static_assert(__builtin_offsetof(struct trapframe, tf_era) == TF_ERA,
    "trap ERA offset");
_Static_assert(__builtin_offsetof(struct trapframe, tf_prmd) == TF_PRMD,
    "trap PRMD offset");
_Static_assert(__builtin_offsetof(struct trapframe, tf_estat) == TF_ESTAT,
    "trap ESTAT offset");
_Static_assert(__builtin_offsetof(struct trapframe, tf_badv) == TF_BADV,
    "trap BADV offset");

#ifdef _KERNEL
struct proc;
void loongarch_save_sigcontext(struct proc *, struct sigcontext *);
int loongarch_restore_sigcontext(struct proc *, const struct sigcontext *);
void loongarch_exception(void);
void loongarch_exception_return(void);
void loongarch_user_return(struct trapframe *);
void loongarch_trap(struct trapframe *);
int loongarch_copyfault(struct trapframe *);
#endif
#endif
#endif
