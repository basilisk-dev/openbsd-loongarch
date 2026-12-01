/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "gprof.h"
#include <stdint.h>

/* Static call discovery for BL. Register-indirect JIRL calls require runtime
 * profiling arcs; their destinations cannot be recovered from one instruction.
 */
void
findcall(nltype *parentp, unsigned long p_lowpc, unsigned long p_highpc)
{
	unsigned long pc, target;
	uint32_t insn, imm;
	int64_t displacement;
	const unsigned char *p;
	nltype *child;

	if (textspace == NULL)
		return;
	if (p_lowpc < s_lowpc)
		p_lowpc = s_lowpc;
	if (p_highpc > s_highpc)
		p_highpc = s_highpc;
	/* Instructions are four-byte aligned; never read a partial instruction. */
	if (p_lowpc > p_highpc || p_highpc - p_lowpc < 4)
		return;
	pc = p_lowpc + ((4 - (p_lowpc & 3)) & 3);
	for (; pc <= p_highpc - 4; pc += 4) {
		p = textspace + (pc - s_lowpc);
		insn = (uint32_t)p[0] | (uint32_t)p[1] << 8 |
		    (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
		if ((insn & 0xfc000000U) != 0x54000000U)
			continue;
		imm = ((insn & 0x3ffU) << 16) | ((insn >> 10) & 0xffffU);
		displacement = imm;
		if (imm & 0x2000000U)
			displacement -= (int64_t)1 << 26;
		displacement *= 4;
		if (displacement < 0 && pc < (unsigned long)-displacement)
			continue;
		target = pc + displacement;
		if (displacement > 0 && target < pc)
			continue;
		if (target < s_lowpc || target >= s_highpc)
			continue;
		child = nllookup(target);
		if (child != NULL && child->value == target)
			addarc(parentp, child, 0L);
	}
}
