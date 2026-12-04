/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/buf.h>
#include <sys/msgbuf.h>
#include <sys/proc.h>
#include <sys/user.h>
#include <sys/reboot.h>
#include <uvm/uvm_extern.h>

/* Filled by the physical-memory/entry bootstrap before calling main(). */
int physmem;
struct user *proc0paddr;
struct trapframe proc0tf;
char machine[] = MACHINE;
int safepri = IPL_NONE;

struct vm_map *exec_map;
struct vm_map *phys_map;
static caddr_t msgbufaddr;
caddr_t vmmap;

void
cpu_startup(void)
{
	vaddr_t minaddr, maxaddr;
	struct pcb *pcb;

	/* proc0's backing pages and initial stack belong to the boot image,
	 * not to this post-UVM allocation phase. Reject a missing handoff. */
	if (proc0paddr == NULL || physmem <= 0 || kernel_map == NULL)
		panic("cpu_startup: incomplete bootstrap handoff");
	proc0.p_addr = proc0paddr;
	pcb = &proc0paddr->u_pcb;
	pcb->pcb_tf = &proc0tf;
	curcpu()->ci_curpcb = pcb;

	/* A wired buffer allocated after UVM initialization. Persistence of
	 * the previous boot's message buffer is not implemented yet. */
	msgbufaddr = km_alloc(round_page(MSGBUFSIZE), &kv_any, &kp_zero, &kd_nowait);
	if (msgbufaddr == NULL)
		panic("cpu_startup: cannot allocate message buffer");
	initmsgbuf(msgbufaddr, round_page(MSGBUFSIZE));
	/* Serialized temporary mapping used by /dev/mem. No physical page
	 * belongs to this VA reservation until the driver maps a request. */
	vmmap = km_alloc(PAGE_SIZE, &kv_any, &kp_none, &kd_nowait);
	if (vmmap == NULL)
		panic("cpu_startup: cannot reserve memory-device window");
	printf("%s", version);
	printf("real mem  = %lu (%luMB)\n", ptoa((psize_t)physmem),
	    ptoa((psize_t)physmem) / (1024 * 1024));

	/* Match the release's exec argument limit and physio allocation model. */
	minaddr = vm_map_min(kernel_map);
	exec_map = uvm_km_suballoc(kernel_map, &minaddr, &maxaddr,
	    16 * NCARGS, VM_MAP_PAGEABLE, FALSE, NULL);
	minaddr = vm_map_min(kernel_map);
	phys_map = uvm_km_suballoc(kernel_map, &minaddr, &maxaddr,
	    VM_PHYS_SIZE, 0, FALSE, NULL);
	if (exec_map == NULL || phys_map == NULL)
		panic("cpu_startup: cannot allocate VM submaps");
	bufinit();
	printf("avail mem = %lu (%luMB)\n", ptoa((psize_t)uvmexp.free),
	    ptoa((psize_t)uvmexp.free) / (1024 * 1024));
	if (boothowto & RB_CONFIG) {
#ifdef BOOT_CONFIG
		user_config();
#else
		printf("kernel does not support -c; continuing\n");
#endif
	}
}
