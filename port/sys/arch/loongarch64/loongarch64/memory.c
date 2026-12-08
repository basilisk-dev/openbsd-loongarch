/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>
#include <dev/ofw/fdt.h>
#include <machine/bootinfo.h>
#include <machine/acpi_boot.h>

struct la_acpi_tables loongarch_acpi_tables;
struct la_acpi_topology loongarch_acpi_topology;
struct la_acpi_pci loongarch_acpi_pci;
int loongarch_acpi_platform;

/* QEMU virt ROM device tree, also copied by our EFI loader. */
#define VIRT_FDT_PA 0x100000UL
#define MAX_RANGES VM_PHYSSEG_MAX
static struct { paddr_t start, end; } available[MAX_RANGES];
static unsigned int nranges;
extern int physmem;
void loongarch_dumpmem_add(paddr_t, psize_t);

static void
reserve(paddr_t start, psize_t size)
{
	paddr_t end;
	unsigned int i;

	if (size == 0)
		return;
	if (start >= (1UL << 48) || size > (1UL << 48) - start)
		panic("memory: invalid reservation");
	end = round_page(start + size);
	start = trunc_page(start);
	for (i = 0; i < nranges; i++) {
		paddr_t a = available[i].start, b = available[i].end;
		if (end <= a || start >= b)
			continue;
		if (start <= a) {
			available[i].start = MIN(end, b);
		} else {
			available[i].end = start;
			if (end < b) {
				if (nranges == MAX_RANGES)
					panic("memory: too many reserved ranges");
				available[nranges].start = end;
				available[nranges++].end = b;
			}
		}
	}
}

static void
loongarch_fdt_init(paddr_t address, uint64_t maximum)
{
	struct fdt_head *fh = (void *)PHYS_TO_DMAP(address);
	uint32_t size, off, len;

	/* Bound the firmware blob before the release parser follows offsets.
	 * QEMU supplies a v17 tree below the image at 2 MiB. */
	size = betoh32(fh->fh_size);
	if (betoh32(fh->fh_magic) != FDT_MAGIC ||
	    betoh32(fh->fh_version) != 17 || size < sizeof(*fh) ||
	    size > maximum)
		panic("memory: invalid QEMU FDT header");
	off = betoh32(fh->fh_struct_off);
	len = betoh32(fh->fh_struct_size);
	if (off < sizeof(*fh) || (off & 3) || len < 4 || (len & 3) ||
	    off > size || len > size - off)
		panic("memory: invalid FDT structure bounds");
	off = betoh32(fh->fh_strings_off);
	len = betoh32(fh->fh_strings_size);
	if (off > size || len > size - off || !fdt_init(fh))
		panic("memory: invalid FDT strings or tree");
}

void
loongarch_memory_init(paddr_t kernel_end)
{
	struct fdt_head *fh = (void *)PHYS_TO_DMAP(VIRT_FDT_PA);
	struct fdt_reg reg;
	void *node, *root;
	char *type;
	uint32_t size, off;
	uint64_t total = 0;
	unsigned int i, j;
	int idx, found = 0;

	loongarch_fdt_init(VIRT_FDT_PA, 0x100000);
	size = betoh32(fh->fh_size);
	root = fdt_find_node("/");
	if (root == NULL)
		panic("memory: missing FDT root");
	for (node = fdt_child_node(root); node; node = fdt_next_node(node)) {
		if (fdt_node_property(node, "device_type", &type) != 7 ||
		    memcmp(type, "memory", 7) != 0)
			continue;
		for (idx = 0; fdt_get_reg(node, idx, &reg) == 0; idx++) {
			if (!reg.size)
				continue;
			if ((reg.addr | reg.size) & PAGE_MASK ||
			    reg.addr >= (1UL << 48) || reg.size > (1UL << 48) - reg.addr ||
			    nranges == MAX_RANGES)
				panic("memory: invalid RAM range");
			for (j = 0; j < nranges; j++)
				if (reg.addr < available[j].end &&
				    reg.addr + reg.size > available[j].start)
					panic("memory: overlapping RAM ranges");
			loongarch_dumpmem_add(reg.addr, reg.size);
			available[nranges].start = reg.addr;
			available[nranges++].end = reg.addr + reg.size;
			if (reg.addr <= 0x200000 && reg.addr + reg.size >= kernel_end)
				found = 1;
			total += atop(reg.size);
		}
	}
	if (!found || total > INT_MAX)
		panic("memory: RAM does not contain loaded image or is too large");
	physmem = total;
	/* Keep low boot parameters, FDT, kernel, and the entire table arena. */
	reserve(0, kernel_end);
	off = betoh32(fh->fh_reserve_off);
	if (off < sizeof(*fh) || (off & 7))
		panic("memory: invalid FDT reservation offset");
	for (;;) {
		uint64_t *r;
		if (off > size || size - off < 16)
			panic("memory: unterminated FDT reservations");
		r = (uint64_t *)((char *)fh + off);
		reg.addr = betoh64(r[0]);
		reg.size = betoh64(r[1]);
		if (!reg.addr && !reg.size)
			break;
		reserve(reg.addr, reg.size);
		off += 16;
	}
	node = fdt_find_node("/reserved-memory");
	for (node = node ? fdt_child_node(node) : NULL; node;
	    node = fdt_next_node(node))
		for (idx = 0; fdt_get_reg(node, idx, &reg) == 0; idx++)
			reserve(reg.addr, reg.size);
	/* An initrd is not yet consumed by this port; never hand its pages to UVM. */
	node = fdt_find_node("/chosen");
	if (node && fdt_node_property(node, "linux,initrd-start", &type) > 0)
		panic("memory: initrd handoff not implemented");
	uvmexp.pagesize = PAGE_SIZE;
	uvm_setpagesize();
	for (i = 0; i < nranges; i++) {
		if (available[i].start == available[i].end)
			continue;
		printf("RAM available: %lx-%lx\n", available[i].start, available[i].end);
		uvm_page_physload(atop(available[i].start), atop(available[i].end),
		    atop(available[i].start), atop(available[i].end), 0);
	}
	printf("OpenBSD/loongarch64: registered %d RAM pages before reservations\n", physmem);
}

static const void *
acpi_map_early(void *arg, uint64_t address, size_t size)
{
	const struct loongarch_bootinfo *info = arg;
	if (!loongarch_acpi_efi_range((void *)PHYS_TO_DMAP(info->memory_map),
	    info->memory_map_size, info->descriptor_size, address, size))
		return NULL;
	return (void *)PHYS_TO_DMAP(address);
}

int
loongarch_acpi_init_early(const struct loongarch_bootinfo *info)
{
	const struct la_acpi_table *table;
	int error;

	if (loongarch_acpi_platform)
		return 0;
	if (info->memory_map == 0 || info->memory_map >= (1ULL << 48) ||
	    info->memory_map_size > (1ULL << 48) - info->memory_map)
		return EINVAL;
	error = loongarch_acpi_find(info->acpi_rsdp, acpi_map_early,
	    (void *)info, &loongarch_acpi_tables);
	if (error)
		return error;
	table = &loongarch_acpi_tables.madt;
	error = loongarch_acpi_madt((void *)PHYS_TO_DMAP(table->address),
	    table->size, &loongarch_acpi_topology);
	if (error)
		return error;
	table = &loongarch_acpi_tables.mcfg;
	if (table->address) {
		error = loongarch_acpi_mcfg((void *)PHYS_TO_DMAP(table->address),
		    table->size, &loongarch_acpi_pci);
		if (error)
			return error;
	}
	loongarch_acpi_platform = 1;
	return 0;
}

/* Loader allocations and ACPI tables remain reserved after the handoff. */
void
loongarch_memory_init_efi(paddr_t kernel_end,
    const struct loongarch_bootinfo *info)
{
	struct loongarch_efi_memory descriptor;
	uint64_t offset, total = 0;
	paddr_t start, end;
	unsigned int i, j;
	int contains_kernel = 0;

	if (info->fdt) {
		if (info->fdt >= (1UL << 48) ||
		    info->fdt_size < sizeof(struct fdt_head) || info->fdt_size > 0x100000 ||
		    info->fdt_size > (1UL << 48) - info->fdt)
			panic("memory: invalid EFI FDT bounds");
		loongarch_fdt_init(info->fdt, info->fdt_size);
	} else if (!info->acpi_rsdp)
		panic("memory: EFI handoff lacks FDT and ACPI");

	if (info->descriptor_size < sizeof(descriptor) ||
	    info->descriptor_size > 4096 ||
	    info->memory_map_size == 0 || info->memory_map_size > 1024 * 1024 ||
	    info->memory_map_size % info->descriptor_size ||
	    info->memory_map == 0 || info->memory_map >= (1UL << 48) ||
	    info->memory_map_size > (1UL << 48) - info->memory_map)
		panic("memory: invalid EFI map bounds");
	if (info->fdt == 0) {
		int error = loongarch_acpi_init_early(info);
		if (error)
			panic("ACPI: invalid or unsupported early tables (%d)", error);
	printf("ACPI early topology: %u cores, %u controllers, %u ECAM windows\n",
	    loongarch_acpi_topology.ncores, loongarch_acpi_topology.ncontrollers,
	    loongarch_acpi_pci.nentries);
	}
	for (offset = 0; offset < info->memory_map_size;
	    offset += info->descriptor_size) {
		memcpy(&descriptor, (void *)PHYS_TO_DMAP(info->memory_map + offset),
		    sizeof(descriptor));
		/* Loader, boot/runtime services, conventional and ACPI RAM. */
		if (descriptor.type < 1 || descriptor.type > 10 || descriptor.type == 8)
			continue;
		if (!descriptor.pages)
			continue;
		start = descriptor.physical_start;
		if ((start & PAGE_MASK) || start >= (1UL << 48) ||
		    descriptor.pages > ((1UL << 48) - start) / PAGE_SIZE)
			panic("memory: invalid EFI RAM range");
		end = start + descriptor.pages * PAGE_SIZE;
		loongarch_dumpmem_add(start, end - start);
		total += descriptor.pages;
		if (start <= 0x200000 && end >= kernel_end)
			contains_kernel = 1;
		/* Keep loader allocations, runtime services and ACPI tables intact.
		 * Boot services memory is reusable only after ExitBootServices. */
		if (descriptor.type != 3 && descriptor.type != 4 && descriptor.type != 7)
			continue;
		if (descriptor.attributes & (1ULL << 63))
			continue;
		for (i = 0; i < nranges;) {
			if (start < available[i].end && end > available[i].start)
				panic("memory: overlapping EFI RAM ranges");
			if (end == available[i].start || start == available[i].end) {
				start = MIN(start, available[i].start);
				end = MAX(end, available[i].end);
				available[i] = available[--nranges];
				i = 0;
			} else
				i++;
		}
		if (nranges == MAX_RANGES)
			panic("memory: too many EFI RAM ranges");
		available[nranges].start = start;
		available[nranges++].end = end;
	}
	if (!contains_kernel || total > INT_MAX || nranges == 0)
		panic("memory: EFI map lacks loaded kernel or usable RAM");
	physmem = total;
	reserve(0, kernel_end);
	/* Sort for stable diagnostics and UVM's segment insertion. */
	for (i = 0; i < nranges; i++)
		for (j = i + 1; j < nranges; j++)
			if (available[j].start < available[i].start) {
				start = available[i].start;
				end = available[i].end;
				available[i] = available[j];
				available[j].start = start;
				available[j].end = end;
			}
	uvmexp.pagesize = PAGE_SIZE;
	uvm_setpagesize();
	for (i = 0; i < nranges; i++) {
		if (available[i].start == available[i].end)
			continue;
		printf("EFI RAM available: %lx-%lx\n", available[i].start, available[i].end);
		uvm_page_physload(atop(available[i].start), atop(available[i].end),
		    atop(available[i].start), atop(available[i].end), 0);
	}
	printf("OpenBSD/loongarch64: EFI memory handoff accepted, %d RAM pages\n", physmem);
}
