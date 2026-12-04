/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/db_machdep.h>
#include <ddb/db_access.h>
#include <ddb/db_interface.h>
#include <ddb/db_sym.h>

static int
db_kernel_address(vaddr_t va)
{
	return (va >= VM_MIN_KERNEL_ADDRESS && va < VM_MAX_KERNEL_ADDRESS) ||
	    (va >= DMAP_MIN_ADDRESS && va < DMAP_MAX_ADDRESS);
}

void
db_stack_trace_print(db_expr_t addr, int have_addr, db_expr_t count,
    char *modif, int (*pr)(const char *, ...))
{
	vaddr_t fp = ddb_regs.tf_fp, pc = ddb_regs.tf_era, next, ra;
	struct trapframe tf;
	int user = 0;

	for (; *modif; modif++) {
		if (*modif == 't') {
			(*pr)("thread selection is not yet supported\n");
			return;
		}
		if (*modif == 'u')
			user = 1;
	}
	if (count < 0 || count > 256)
		count = 256;
	if (have_addr) {
		fp = (vaddr_t)addr;
		pc = 0;
	}
	while (count-- > 0) {
		if (!user && ((pc && !db_kernel_address(pc)) ||
		    (fp && !db_kernel_address(fp)))) {
			(*pr)("end of kernel trace\n");
			break;
		}
		if (pc) {
			db_printsym(pc, DB_STGY_PROC, pr);
			(*pr)("\n");
		}
		if (fp == 0)
			break;
		if (fp < 16 || (fp & 15)) {
			(*pr)("invalid frame pointer: %lx\n", fp);
			break;
		}
		/* DDB kernels retain frame pointers, including leaf functions.
		 * LLVM's frame record is previous FP at fp-16 and RA at fp-8.
		 */
		db_read_bytes(fp - 16, sizeof(next), &next);
		db_read_bytes(fp - 8, sizeof(ra), &ra);
		if (ra == (vaddr_t)loongarch_exception_return) {
			/* loongarch_trap's entry SP (its FP) points at the full
			 * assembly trapframe, above the compiler's saved record.
			 */
			db_read_bytes(fp, sizeof(tf), &tf);
			pc = tf.tf_era;
			next = tf.tf_fp;
			(*pr)("--- exception %lu ---\n",
			    (tf.tf_estat >> LA_ESTAT_ECODE_SHIFT) & LA_ESTAT_ECODE_MASK);
			if ((tf.tf_prmd & LA_PRMD_PPLV) == 3) {
				if (!user) {
					(*pr)("end of kernel trace\n");
					break;
				}
				fp = next;
				continue;
			}
		} else
			pc = ra;
		if (next != 0 && next <= fp) {
			(*pr)("non-increasing frame pointer: %lx\n", next);
			break;
		}
		fp = next;
	}
}
