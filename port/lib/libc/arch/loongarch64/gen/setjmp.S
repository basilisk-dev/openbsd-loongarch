/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "DEFS.h"
ENTRY(setjmp)
    ori $a1, $zero, 1
    b _libc_sigsetjmp
END_STRONG(setjmp)
ENTRY(longjmp)
    b _libc_siglongjmp
END_STRONG(longjmp)
