/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>
#include <dev/ofw/fdt.h>

/* QEMU virt direct-ELF FDT location; firmware loader handoff is still pending. */
#define VIRT_FDT_PA 0x100000UL
#define MAX_RANGES VM_PHYSSEG_MAX
static struct { paddr_t start, end; } available[MAX_RANGES];
static unsigned int nranges;
extern int physmem;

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

void
loongarch_memory_init(paddr_t kernel_end)
{
	struct fdt_head *fh = (void *)PHYS_TO_DMAP(VIRT_FDT_PA);
	struct fdt_reg reg;
	void *node, *root;
	char *type;
	uint32_t size, off, len;
	uint64_t total = 0;
	unsigned int i, j;
	int idx, found = 0;

	/* Bound the firmware blob before the release parser follows offsets.
	 * QEMU supplies a v17 tree below the image at 2 MiB. */
	size = betoh32(fh->fh_size);
	if (betoh32(fh->fh_magic) != FDT_MAGIC ||
	    betoh32(fh->fh_version) != 17 || size < sizeof(*fh) ||
	    size > 0x100000)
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
