/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_DB_INSTRUCTION_H_
#define _MACHINE_DB_INSTRUCTION_H_

#include <sys/types.h>

#define DB_LA_BRANCH 1
#define DB_LA_CALL 2
#define DB_LA_RETURN 4

int db_la_instruction(uint32_t);
uint64_t db_la_branch_target(uint32_t, uint64_t, const register_t *);

#endif
