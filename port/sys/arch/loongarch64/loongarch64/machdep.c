/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <sys/user.h>
#include <sys/reboot.h>
#include <dev/ofw/fdt.h>
#include <uvm/uvm_extern.h>
#include <machine/timer.h>
#include <machine/bootinfo.h>

extern char __kernel_start[], etext[], __rodata_end[], __kernel_end[];
extern char __table_start[], __table_end[], proc0_uarea[];
extern struct user *proc0paddr;
extern struct trapframe proc0tf;
void loongarch_memory_init(paddr_t);
void loongarch_memory_init_efi(paddr_t, const struct loongarch_bootinfo *);
paddr_t loongarch_acpi_rsdp;
int main(void *);

static void
loongarch_bootargs(char *direct_args)
{
	void *chosen = fdt_find_node("/chosen");
	char *args;
	int len, flag = 0;

	if (chosen == NULL ||
	    (len = fdt_node_property(chosen, "bootargs", &args)) <= 0) {
		args = direct_args;
		len = strlen(args) + 1;
	}
	if (len == 1)
		return;
	if (len > 256 || args[len - 1] != '\0') {
		printf("bootargs: invalid or oversized property\n");
		return;
	}
	printf("bootargs: %s\n", args);
	for (int i = 0; i < len - 1; i++) {
		if (args[i] == ' ' || args[i] == '\t') {
			flag = 0;
			continue;
		}
		if (args[i] == '-' && (i == 0 || args[i - 1] == ' ' ||
		    args[i - 1] == '\t')) {
			flag = 1;
			continue;
		}
		if (!flag)
			continue;
		switch (args[i]) {
		case 'a': boothowto |= RB_ASKNAME; break;
		case 's': boothowto |= RB_SINGLE; break;
		default: printf("bootargs: unsupported flag %c\n", args[i]); break;
		}
	}
}

static paddr_t
image_pa(const void *va)
{
	return (vaddr_t)va - KERNBASE + 0x200000;
}

void
initloongarch(register_t boot_protocol, paddr_t cmdline_pa)
{
	struct pmap_bootstrap_info bi = {
		.kernel_start = image_pa(__kernel_start),
		.text_end = image_pa(etext),
		.rodata_end = image_pa(__rodata_end),
		.kernel_end = image_pa(__kernel_end),
		.table_start = image_pa(__table_start),
		.table_end = image_pa(__table_end),
	};
	paddr_t tables_end;
	char direct_args[256] = { 0 };
	struct loongarch_bootinfo bootinfo;
	int efi = boot_protocol == LOONGARCH_BOOTINFO_MAGIC;

	/* QEMU direct boot passes a0=1, a1=command-line physical address.
	 * Its boot-info ROM occupies [0, 1 MiB), including valid address zero.
	 * Copy before UVM starts; EFI uses the versioned bootinfo below.
	 */
	if (boot_protocol == 1 && cmdline_pa <= 0x100000 - sizeof(direct_args)) {
		char *args = (char *)PHYS_TO_DMAP(cmdline_pa);
		if (strnlen(args, sizeof(direct_args)) < sizeof(direct_args))
			strlcpy(direct_args, args, sizeof(direct_args));
	}

	proc0paddr = (struct user *)proc0_uarea;
	proc0.p_addr = proc0paddr;
	proc0.p_cpu = curcpu();
	proc0paddr->u_pcb.pcb_tf = &proc0tf;
	curcpu()->ci_curpcb = &proc0paddr->u_pcb;
	consinit();
	loongarch_timer_init();
	printf("OpenBSD/loongarch64: entered linked kernel\n");
	tables_end = pmap_bootstrap(&bi);
	printf("OpenBSD/loongarch64: permanent pmap installed, tables end %lx\n",
	    tables_end);
	if (efi) {
		if (cmdline_pa == 0 || cmdline_pa >= (1UL << 48) - sizeof(bootinfo))
			panic("boot: invalid EFI bootinfo address");
		memcpy(&bootinfo, (void *)PHYS_TO_DMAP(cmdline_pa), sizeof(bootinfo));
		if (bootinfo.magic != LOONGARCH_BOOTINFO_MAGIC ||
		    bootinfo.version != LOONGARCH_BOOTINFO_VERSION ||
		    bootinfo.size != sizeof(bootinfo) ||
		    bootinfo.cmdline[sizeof(bootinfo.cmdline) - 1] != 0)
			panic("boot: unsupported EFI handoff");
		if (bootinfo.random_seeded == 1)
			boothowto |= RB_GOODRANDOM;
		strlcpy(direct_args, bootinfo.cmdline, sizeof(direct_args));
		loongarch_acpi_rsdp = bootinfo.acpi_rsdp;
		memcpy(bootduid, bootinfo.bootduid, sizeof(bootduid));
		loongarch_memory_init_efi(bi.table_end, &bootinfo);
	} else {
		loongarch_memory_init(bi.table_end);
	}
	loongarch_bootargs(direct_args);
	printf("OpenBSD/loongarch64: entering MI main\n");
	main(&proc0tf);
	panic("main returned");
}
