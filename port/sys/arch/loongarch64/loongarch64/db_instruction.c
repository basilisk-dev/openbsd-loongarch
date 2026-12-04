/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <machine/db_instruction.h>

/* Classify base-ISA control transfers for MI software single stepping.
 * A conditional branch needs breakpoints at both its target and PC + 4;
 * decoding the target does not require evaluating the branch condition.
 */
int
db_la_instruction(uint32_t insn)
{

	switch (insn >> 26) {
	case 0x10: /* beqz */
	case 0x11: /* bnez */
	case 0x14: /* b */
	case 0x16: /* beq */
	case 0x17: /* bne */
	case 0x18: /* blt */
	case 0x19: /* bge */
	case 0x1a: /* bltu */
	case 0x1b: /* bgeu */
		return DB_LA_BRANCH;
	case 0x12: /* bceqz/bcnez; bit 9 is reserved */
		return (insn & 0x200) ? 0 : DB_LA_BRANCH;
	case 0x13: /* jirl */
		if (insn == 0x4c000020) /* jirl zero, ra, 0 */
			return DB_LA_BRANCH | DB_LA_RETURN;
		return DB_LA_BRANCH | ((insn & 31) == 1 ? DB_LA_CALL : 0);
	case 0x15: /* bl */
		return DB_LA_BRANCH | DB_LA_CALL;
	default:
		return 0;
	}
}

uint64_t
db_la_branch_target(uint32_t insn, uint64_t pc, const register_t *regs)
{
	uint64_t imm, sign, base = pc;
	unsigned int bits, rj;

	if (!db_la_instruction(insn))
		return pc + 4;
	imm = (insn >> 10) & 0xffff;
	bits = 16;
	switch (insn >> 26) {
	case 0x10:
	case 0x11:
	case 0x12:
		imm |= (uint64_t)(insn & 31) << 16;
		bits = 21;
		break;
	case 0x14:
	case 0x15:
		imm |= (uint64_t)(insn & 0x3ff) << 16;
		bits = 26;
		break;
	case 0x13:
		rj = (insn >> 5) & 31;
		base = rj == 0 ? 0 : regs[rj];
		break;
	}
	/* Unsigned arithmetic gives architectural wraparound without signed
	 * overflow or shifting a negative signed value. Immediates count words.
	 */
	sign = (uint64_t)1 << (bits - 1);
	return base + (((imm ^ sign) - sign) << 2);
}
