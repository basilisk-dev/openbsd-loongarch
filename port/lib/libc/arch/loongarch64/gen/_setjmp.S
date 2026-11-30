/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "DEFS.h"
#include "jmp_private.h"
ENTRY(_setjmp)
    st.d $zero, $a0, 0
    SAVE_CONTEXT
END_STRONG(_setjmp)
ENTRY(_longjmp)
    RESTORE_CONTEXT
END_STRONG(_longjmp)
