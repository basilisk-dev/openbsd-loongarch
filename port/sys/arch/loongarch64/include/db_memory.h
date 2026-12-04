/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_DB_MEMORY_H_
#define _MACHINE_DB_MEMORY_H_

#include <sys/types.h>

/* The reader validates physical RAM before accessing a directory entry.
 * Call only with other CPUs quiesced; no VM locks or allocation are used.
 * The translated leaf address must still be checked against RAM by the caller.
 */
int db_la_translate(uint64_t, uint64_t, int,
    int (*)(void *, uint64_t, uint64_t *), void *, uint64_t *);

#endif
