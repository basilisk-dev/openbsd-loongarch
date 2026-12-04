/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/db_machdep.h>
#include <ddb/db_command.h>
#include <ddb/db_extern.h>
#include <ddb/db_variables.h>
#include <dev/cons.h>

extern label_t *db_recover;
extern char loongarch_ddb_entry[];
db_regs_t ddb_regs;

static int
db_readonly(struct db_variable *vp, db_expr_t *value, int op)
{
    if (op == DB_VAR_GET)
        *value = *vp->valuep;
    else
        db_error("DDB: read-only register\n");
    return 0;
}

struct db_variable db_regs[] = {
    { "r0", (long *)&ddb_regs.tf_r[0], db_readonly },
    { "r1", (long *)&ddb_regs.tf_r[1], FCN_NULL },
    { "r2", (long *)&ddb_regs.tf_r[2], FCN_NULL },
    { "r3", (long *)&ddb_regs.tf_r[3], FCN_NULL },
    { "r4", (long *)&ddb_regs.tf_r[4], FCN_NULL },
    { "r5", (long *)&ddb_regs.tf_r[5], FCN_NULL },
    { "r6", (long *)&ddb_regs.tf_r[6], FCN_NULL },
    { "r7", (long *)&ddb_regs.tf_r[7], FCN_NULL },
    { "r8", (long *)&ddb_regs.tf_r[8], FCN_NULL },
    { "r9", (long *)&ddb_regs.tf_r[9], FCN_NULL },
    { "r10", (long *)&ddb_regs.tf_r[10], FCN_NULL },
    { "r11", (long *)&ddb_regs.tf_r[11], FCN_NULL },
    { "r12", (long *)&ddb_regs.tf_r[12], FCN_NULL },
    { "r13", (long *)&ddb_regs.tf_r[13], FCN_NULL },
    { "r14", (long *)&ddb_regs.tf_r[14], FCN_NULL },
    { "r15", (long *)&ddb_regs.tf_r[15], FCN_NULL },
    { "r16", (long *)&ddb_regs.tf_r[16], FCN_NULL },
    { "r17", (long *)&ddb_regs.tf_r[17], FCN_NULL },
    { "r18", (long *)&ddb_regs.tf_r[18], FCN_NULL },
    { "r19", (long *)&ddb_regs.tf_r[19], FCN_NULL },
    { "r20", (long *)&ddb_regs.tf_r[20], FCN_NULL },
    { "r21", (long *)&ddb_regs.tf_r[21], FCN_NULL },
    { "r22", (long *)&ddb_regs.tf_r[22], FCN_NULL },
    { "r23", (long *)&ddb_regs.tf_r[23], FCN_NULL },
    { "r24", (long *)&ddb_regs.tf_r[24], FCN_NULL },
    { "r25", (long *)&ddb_regs.tf_r[25], FCN_NULL },
    { "r26", (long *)&ddb_regs.tf_r[26], FCN_NULL },
    { "r27", (long *)&ddb_regs.tf_r[27], FCN_NULL },
    { "r28", (long *)&ddb_regs.tf_r[28], FCN_NULL },
    { "r29", (long *)&ddb_regs.tf_r[29], FCN_NULL },
    { "r30", (long *)&ddb_regs.tf_r[30], FCN_NULL },
    { "r31", (long *)&ddb_regs.tf_r[31], FCN_NULL },
    { "ra", (long *)&ddb_regs.tf_ra, FCN_NULL },
    { "sp", (long *)&ddb_regs.tf_sp, FCN_NULL },
    { "fp", (long *)&ddb_regs.tf_fp, FCN_NULL },
    { "pc", (long *)&ddb_regs.tf_era, FCN_NULL },
    { "prmd", (long *)&ddb_regs.tf_prmd, db_readonly },
    { "estat", (long *)&ddb_regs.tf_estat, db_readonly },
    { "badv", (long *)&ddb_regs.tf_badv, db_readonly },
};
struct db_variable *db_eregs = db_regs + nitems(db_regs);

int
kdb_trap(int type, db_regs_t *tf)
{
    unsigned long state = intr_disable();
    int s;

    /* Recover faults in debugger commands before VM fault handling can take
     * a lock held by a stopped CPU. Do not overwrite the original frame.
     */
    if (db_active && db_cpus_stopped()) {
        if (db_recover != NULL)
            db_error("DDB: fault in debugger command\n");
        intr_restore(state);
        return 0;
    }
    /* The explicit entry routine has no displaced instruction to reexecute.
     * This also lets CPUs stopped by a polling entry return after resume.
     */
    if (type == LA_ECODE_BRK && tf->tf_era == (vaddr_t)loongarch_ddb_entry) {
        tf->tf_era += 4;
        type = -1;
    }
    if (!db_mp_enter()) {
        intr_restore(state);
        return 1;
    }
    ddb_regs = *tf;
    ddb_regs.tf_r[0] = 0;
    s = splhigh();
    db_active++;
    cnpollc(1);
    db_trap(type, 0);
    cnpollc(0);
    db_active--;
    ddb_regs.tf_r[0] = 0;
    *tf = ddb_regs;
    db_mp_leave();
    splx(s);
    intr_restore(state);
    return 1;
}

void
db_machine_init(void)
{
    /* Static ownership/state starts clear, including before CPU attachment. */
}
