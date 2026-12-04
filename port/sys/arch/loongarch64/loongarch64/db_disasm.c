/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/db_machdep.h>
#include <ddb/db_access.h>
#include <ddb/db_interface.h>
#include <ddb/db_output.h>
#include <ddb/db_sym.h>

/* Control-transfer disassembly for stepping. Other instructions are displayed
 * as their exact word until a complete ISA disassembler is provided.
 */
vaddr_t
db_disasm(vaddr_t pc, int altfmt)
{
	static const char *const conditional[] = {
		"beq", "bne", "blt", "bge", "bltu", "bgeu"
	};
	uint32_t insn = db_get_value(pc, 4, 0);
	unsigned int op = insn >> 26, rj = (insn >> 5) & 31;
	register_t regs[32] = {0};

	(void)altfmt;
	if (db_la_instruction(insn)) {
		if (inst_return(insn)) {
			db_printf("ret\n");
			return pc + 4;
		}
		switch (op) {
		case 0x10:
		case 0x11:
			db_printf("%s\tr%u, ", op == 0x10 ? "beqz" : "bnez", rj);
			break;
		case 0x12:
			db_printf("%s\tfcc%u, ",
			    (insn & 0x100) ? "bcnez" : "bceqz", rj & 7);
			break;
		case 0x13:
			db_printf("jirl\tr%u, r%u, %ld\n", insn & 31, rj,
			    (long)db_la_branch_target(insn, 0, regs));
			return pc + 4;
		case 0x14:
		case 0x15:
			db_printf("%s\t", op == 0x14 ? "b" : "bl");
			break;
		default:
			db_printf("%s\tr%u, r%u, ", conditional[op - 0x16],
			    rj, insn & 31);
			break;
		}
		db_printsym(db_la_branch_target(insn, pc, regs), DB_STGY_ANY,
		    db_printf);
		db_printf("\n");
	} else if (inst_trap_return(insn))
		db_printf("ertn\n");
	else if ((insn & 0xffff8000) == BKPT_INST)
		db_printf("break\t%u\n", insn & 0x7fff);
	else if ((insn & 0xffff8000) == 0x002b0000)
		db_printf("syscall\t%u\n", insn & 0x7fff);
	else if (insn == 0x03400000)
		db_printf("nop\n");
	else
		db_printf(".word\t0x%08x\n", insn);
	return pc + 4;
}
