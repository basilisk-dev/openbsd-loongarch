/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/proc.h>
#include <sys/user.h>
#include <sys/reboot.h>
#include <sys/exec_elf.h>
#include <dev/ofw/fdt.h>
#include <uvm/uvm_extern.h>
#include <machine/timer.h>
#include <machine/bootinfo.h>
#include <machine/acpi_boot.h>
#ifdef DDB
#include <machine/db_machdep.h>
#include <ddb/db_extern.h>
#endif

extern char __kernel_start[], etext[], __rodata_end[], __kernel_end[];
extern char __table_start[], __table_end[], proc0_uarea[];
extern struct user *proc0paddr;
extern struct trapframe proc0tf;
void loongarch_memory_init(paddr_t);
void loongarch_memory_init_efi(paddr_t, const struct loongarch_bootinfo *);
void loongarch_consinit_efi(const struct loongarch_bootinfo *);
paddr_t loongarch_acpi_rsdp;
char *ssym, *esym;
int main(void *);

static void
loongarch_bootargs(char *direct_args)
{
	void *chosen = loongarch_acpi_platform ? NULL : fdt_find_node("/chosen");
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
		case 'd': boothowto |= RB_KDB; break;
		case 'c': boothowto |= RB_CONFIG; break;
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
	curcpu()->ci_hwid = csr_read(LA_CSR_CPUID) & 0x3ff;
	if (efi) {
		if (cmdline_pa == 0 || cmdline_pa >= (1UL << 48) - sizeof(bootinfo))
			panic("boot: invalid EFI bootinfo address");
        memset(&bootinfo, 0, sizeof(bootinfo));
        memcpy(&bootinfo, (void *)PHYS_TO_DMAP(cmdline_pa), 16);
        if (!((bootinfo.version == 3 && bootinfo.size ==
            __builtin_offsetof(struct loongarch_bootinfo, symbols)) ||
            (bootinfo.version == 4 && bootinfo.size ==
            __builtin_offsetof(struct loongarch_bootinfo, framebuffer)) ||
            (bootinfo.version == LOONGARCH_BOOTINFO_VERSION &&
            bootinfo.size == sizeof(bootinfo))))
            panic("boot: unsupported EFI handoff version/size");
        memcpy(&bootinfo, (void *)PHYS_TO_DMAP(cmdline_pa), bootinfo.size);
		if (bootinfo.magic != LOONGARCH_BOOTINFO_MAGIC ||
		    bootinfo.cmdline[sizeof(bootinfo.cmdline) - 1] != 0)
			panic("boot: unsupported EFI handoff");
		loongarch_consinit_efi(&bootinfo);
	}
	consinit();
	loongarch_timer_init();
	printf("OpenBSD/loongarch64: entered linked kernel\n");
	tables_end = pmap_bootstrap(&bi);
	printf("OpenBSD/loongarch64: permanent pmap installed, tables end %lx\n",
	    tables_end);
	if (efi) {
		if (bootinfo.random_seeded == 1)
			boothowto |= RB_GOODRANDOM;
		strlcpy(direct_args, bootinfo.cmdline, sizeof(direct_args));
		loongarch_acpi_rsdp = bootinfo.acpi_rsdp;
		memcpy(bootduid, bootinfo.bootduid, sizeof(bootduid));
        if (bootinfo.symbols_size != 0) {
            Elf64_Ehdr *eh;
            Elf64_Shdr *sh;
            uint64_t size = bootinfo.symbols_size;
            unsigned int i;
            if (bootinfo.symbols == 0 || bootinfo.symbols >= (1UL << 48) ||
                size < sizeof(*eh) || size > LOONGARCH_BOOTINFO_SYMBOLS_MAX ||
                size > (1UL << 48) - bootinfo.symbols)
                panic("boot: invalid kernel symbol bounds");
            eh = (void *)PHYS_TO_DMAP(bootinfo.symbols);
            if (memcmp(eh->e_ident, "\177ELF\2\1\1", 7) ||
                eh->e_machine != 258 || eh->e_shentsize != sizeof(*sh) ||
                eh->e_shnum == 0 || eh->e_shoff > size ||
                eh->e_shnum * sizeof(*sh) > size - eh->e_shoff)
                panic("boot: invalid kernel symbol header");
            sh = (void *)((char *)eh + eh->e_shoff);
            for (i = 0; i < eh->e_shnum; i++) {
                if (sh[i].sh_type != SHT_SYMTAB && sh[i].sh_type != SHT_STRTAB)
                    continue;
                if (sh[i].sh_offset > size || sh[i].sh_size > size - sh[i].sh_offset)
                    panic("boot: invalid kernel symbol section");
                if (sh[i].sh_type == SHT_SYMTAB &&
                    (sh[i].sh_link >= eh->e_shnum ||
                    sh[sh[i].sh_link].sh_type != SHT_STRTAB ||
                    sh[i].sh_entsize != sizeof(Elf64_Sym) ||
                    sh[i].sh_size % sizeof(Elf64_Sym)))
                    panic("boot: invalid kernel symbol table");
            }
            ssym = (char *)eh;
            esym = ssym + size;
            printf("OpenBSD/loongarch64: retained %llu bytes of ELF symbols\n",
                (unsigned long long)size);
        }
		loongarch_memory_init_efi(bi.table_end, &bootinfo);
	} else {
		loongarch_memory_init(bi.table_end);
	}
	loongarch_bootargs(direct_args);
#ifdef DDB
	ddb_init();
	if (boothowto & RB_KDB)
		db_enter();
#endif
	printf("OpenBSD/loongarch64: entering MI main\n");
	main(&proc0tf);
	panic("main returned");
}
