/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_DB_MACHDEP_H_
#define _MACHINE_DB_MACHDEP_H_

#include <sys/param.h>
#include <uvm/uvm_extern.h>
#include <machine/frame.h>
#include <machine/loongarchreg.h>
#include <machine/db_instruction.h>

typedef long db_expr_t;
typedef struct trapframe db_regs_t;
extern db_regs_t ddb_regs;
#define DDB_REGS (&ddb_regs)

#define PC_REGS(regs) ((vaddr_t)(regs)->tf_era)
#define SET_PC_REGS(regs, value) ((regs)->tf_era = (register_t)(value))

#define BKPT_INST 0x002a0000 /* break 0 */
#define BKPT_SIZE 4
#define BKPT_SET(inst) BKPT_INST
#define PC_ADVANCE(regs) ((regs)->tf_era += BKPT_SIZE)
#define IS_BREAKPOINT_TRAP(type, code) ((type) == LA_ECODE_BRK)
#define IS_WATCHPOINT_TRAP(type, code) 0

#define SOFTWARE_SSTEP
#define inst_trap_return(ins) ((uint32_t)(ins) == 0x06483800) /* ertn */
#define inst_return(ins) (db_la_instruction(ins) & DB_LA_RETURN)
#define inst_call(ins) (db_la_instruction(ins) & DB_LA_CALL)
#define inst_branch(ins) (db_la_instruction(ins) & DB_LA_BRANCH)
#define branch_taken(ins, pc, fun, regs) \
    db_la_branch_target((ins), (pc), (regs)->tf_r)
/* No branch delay slot. bd=1 names the instruction already being counted by
 * MI db_run; bd=0 names the sequential successor used for single stepping.
 */
#define next_instr_address(pc, bd) ((pc) + ((bd) ? 0 : 4))

int kdb_trap(int, db_regs_t *);
void db_machine_init(void);
/* Backend contracts: memory access requires acknowledged CPU quiescence;
 * instruction synchronization must not acquire ordinary pmap locks.
 */
int db_cpus_stopped(void);
void db_sync_instruction(void);
int db_mp_enter(void);
void db_mp_leave(void);
void db_mp_poll(void);
void db_mp_ipi(struct trapframe *);

#endif
