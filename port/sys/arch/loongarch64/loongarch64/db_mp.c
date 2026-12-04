/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/atomic.h>
#include <machine/db_machdep.h>
#include <machine/ipi.h>
#include <machine/tlb.h>

/* No kernel locks: an interrupted CPU can own any of them. The owner is a
 * dense CPU index plus one; zero means no debugger session. Per-CPU states
 * handshake both stop and resume before ownership is released.
 */
#define DB_REQUEST 1
#define DB_STOPPED 2
#define DB_RESUME 3
static volatile unsigned int db_owner;
static volatile unsigned int db_state[MAXCPUS];
static unsigned int db_targets[MAXCPUS];
static unsigned int db_ntargets;
static int db_ready;

void
db_sync_instruction(void)
{
	/* Remote CPUs execute the same barriers before acknowledging resume.
	 * Do not use pmap_proc_iflush: it acquires ordinary VM locks.
	 */
	__asm__ volatile("dbar 0; ibar 0" ::: "memory");
}

static void
db_wait_cycle(void)
{
	/* Keep synchronous shootdowns progressing even with interrupts masked.
	 * Avoid CPU_BUSY_CYCLE here: it will also poll for debugger entry.
	 */
	loongarch_tlb_service();
	__asm__ volatile("nop" ::: "memory");
}

int
db_mp_enter(void)
{
	unsigned int id = cpu_number(), owner, i;
	struct cpu_info *ci;
	CPU_INFO_ITERATOR cii;

	KASSERT((csr_read(LA_CSR_CRMD) & LA_CRMD_IE) == 0);
	for (;;) {
		owner = atomic_cas_uint(&db_owner, 0, id + 1);
		if (owner == 0)
			break;
		KASSERT(owner != id + 1);
		/* Simultaneous entries join the current stop request. A CPU that
		 * enters during resume waits for ownership and starts a new session.
		 */
		while (atomic_load_int(&db_owner) != 0) {
			if (atomic_load_int(&db_state[id]) == DB_REQUEST) {
				membar_producer();
				atomic_store_int(&db_state[id], DB_STOPPED);
				while (atomic_load_int(&db_state[id]) != DB_RESUME)
					db_wait_cycle();
				membar_consumer();
				db_sync_instruction();
				membar_producer();
				atomic_store_int(&db_state[id], 0);
				return 0;
			}
			db_wait_cycle();
		}
	}
	membar_enter();
	db_ready = 0;
	db_ntargets = 0;
	CPU_INFO_FOREACH(cii, ci) {
		if (ci == curcpu() || ci->ci_ipi_handler == NULL)
			continue;
		KASSERT(ci->ci_ipi_mask & LOONGARCH_IPI_DDB);
		KASSERT(ci->ci_cpuid < MAXCPUS);
		i = ci->ci_cpuid;
		KASSERT(atomic_load_int(&db_state[i]) == 0);
		db_targets[db_ntargets++] = i;
		atomic_store_int(&db_state[i], DB_REQUEST);
		membar_producer();
		loongarch_ipi_send(ci->ci_hwid, LOONGARCH_IPI_DDB);
	}
	for (i = 0; i < db_ntargets; i++) {
		while (atomic_load_int(&db_state[db_targets[i]]) != DB_STOPPED)
			db_wait_cycle();
	}
	membar_consumer();
	db_ready = 1;
	return 1;
}

int
db_cpus_stopped(void)
{
	return atomic_load_int(&db_owner) == cpu_number() + 1 && db_ready;
}

void
db_mp_leave(void)
{
	unsigned int i;

	KASSERT(db_cpus_stopped());
	db_ready = 0;
	db_sync_instruction();
	membar_producer();
	for (i = 0; i < db_ntargets; i++)
		atomic_store_int(&db_state[db_targets[i]], DB_RESUME);
	for (i = 0; i < db_ntargets; i++) {
		while (atomic_load_int(&db_state[db_targets[i]]) != 0)
			db_wait_cycle();
	}
	db_ntargets = 0;
	membar_exit();
	atomic_store_int(&db_owner, 0);
}

void
db_mp_poll(void)
{
	if (atomic_load_int(&db_state[cpu_number()]) == DB_REQUEST)
		db_enter();
}

void
db_mp_ipi(struct trapframe *tf)
{
	if (atomic_load_int(&db_state[cpu_number()]) == DB_REQUEST)
		kdb_trap(-1, tf);
}
