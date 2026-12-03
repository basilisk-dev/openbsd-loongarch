/* LoongArch CardBus resource mapping. */
#ifndef _MACHINE_RBUS_MACHDEP_H_
#define _MACHINE_RBUS_MACHDEP_H_

struct pci_attach_args;
#define md_space_map(rbt, addr, size, flags, bshp) \
	bus_space_map((rbt)->rb_bt, (addr), (size), (flags), (bshp))
#define md_space_unmap(rbt, bsh, size, addrp) \
	loongarch_rbus_unmap((rbt)->rb_bt, (bsh), (size), (addrp))

void loongarch_rbus_unmap(bus_space_tag_t, bus_space_handle_t,
    bus_size_t, bus_addr_t *);
rbus_tag_t rbus_pccbb_parent_io(struct device *, struct pci_attach_args *);
rbus_tag_t rbus_pccbb_parent_mem(struct device *, struct pci_attach_args *);
void pccbb_attach_hook(struct device *, struct device *, struct pci_attach_args *);

#endif
