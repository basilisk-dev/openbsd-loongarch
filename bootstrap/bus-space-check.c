/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <uvm/uvm_extern.h>
#include <machine/bus.h>

static uint64_t bus_ram[16] __aligned(PAGE_SIZE);

int
probe_bus_space(void)
{
    bus_space_tag_t t = &loongarch64_bs_tag;
    bus_space_t translated = loongarch64_bs_tag;
    bus_space_handle_t h, sub, uart, unchanged;
    unsigned long dmw2 = csr_read(LA_CSR_DMW2);
    uint8_t scratch, bytes[25], result[25];
    uint64_t words[3] = {0x123456789abcdef0UL, 0xfedcba9876543210UL, 73};
    uint64_t got[3];
    int ok = 1;

    csr_write(LA_CSR_DMW2, IO_DMAP_BASE | 1); /* PLV0, strongly ordered */
    __asm__ volatile("ibar 0" ::: "memory");
    ok &= bus_space_map(t, (bus_addr_t)bus_ram, sizeof(bus_ram),
        BUS_SPACE_MAP_CACHEABLE | BUS_SPACE_MAP_LINEAR, &h) == 0;
    ok &= h == PHYS_TO_DMAP((paddr_t)bus_ram);
    ok &= bus_space_vaddr(t, h) == (void *)h;
    bus_space_write_1(t, h, 0, 0x12);
    bus_space_write_2(t, h, 2, 0x3456);
    bus_space_write_4(t, h, 4, 0x789abcde);
    bus_space_write_8(t, h, 8, words[0]);
    ok &= bus_space_read_1(t, h, 0) == 0x12;
    ok &= bus_space_read_2(t, h, 2) == 0x3456;
    ok &= bus_space_read_4(t, h, 4) == 0x789abcde;
    ok &= bus_space_read_8(t, h, 8) == words[0];
    ok &= bus_space_subregion(t, h, 8, 24, &sub) == 0 && sub == h + 8;
    bus_space_write_region_8(t, sub, 0, words, 3);
    bus_space_read_region_8(t, sub, 0, got, 3);
    ok &= memcmp(words, got, sizeof(words)) == 0;
    /* Raw lengths are bytes, with deliberately unaligned RAM buffers. */
    memcpy(bytes + 1, words, sizeof(words));
    memset(result, 0xa5, sizeof(result));
    bus_space_write_raw_region_8(t, sub, 0, bytes + 1, 24);
    bus_space_read_raw_region_8(t, sub, 0, result + 1, 24);
    ok &= result[0] == 0xa5 && memcmp(result + 1, bytes + 1, 24) == 0;
    bus_space_write_raw_multi_8(t, sub, 0, bytes + 1, 24);
    ok &= bus_space_read_8(t, sub, 0) == words[2];
    bus_space_read_raw_multi_8(t, sub, 0, result + 1, 24);
    for (int i = 0; i < 3; i++)
        ok &= memcmp(result + 1 + i * 8, &words[2], 8) == 0;
    bus_space_write_region_8(t, h, 0, words, 3);
    bus_space_copy_region_8(t, h, 0, h, 8, 3);
    bus_space_read_region_8(t, h, 8, got, 3);
    ok &= memcmp(words, got, sizeof(words)) == 0;
    bus_space_copy_region_8(t, h, 8, h, 0, 3);
    bus_space_read_region_8(t, h, 0, got, 3);
    ok &= memcmp(words, got, sizeof(words)) == 0;
    bus_space_set_region_4(t, h, 0, 0xfeedface, 3);
    for (int i = 0; i < 3; i++)
        ok &= bus_space_read_4(t, h, i * 4) == 0xfeedface;
    translated.bus_base = (bus_addr_t)bus_ram;
    ok &= bus_space_map(&translated, 8, 8, BUS_SPACE_MAP_CACHEABLE, &sub) == 0;
    ok &= sub == h + 8;
    unchanged = 0x1234;
    ok &= bus_space_map(t, ~0UL, 8, 0, &unchanged) == EINVAL;
    ok &= bus_space_map(t, 0, ~0UL, 0, &unchanged) == EINVAL;
    ok &= bus_space_map(t, 0, 0, 0, &unchanged) == EINVAL;
    ok &= bus_space_subregion(t, h, ~0UL, 8, &unchanged) == EINVAL;
    ok &= unchanged == 0x1234;
    ok &= bus_space_mmap(t, 0x100000, PAGE_SIZE, PROT_READ, 0) ==
        (0x101000 | PMAP_DEVICE);
    ok &= bus_space_mmap(t, 0x100000, -1, PROT_READ, 0) == (paddr_t)-1;
    ok &= bus_space_mmap(t, ~0UL, PAGE_SIZE, PROT_READ, 0) == (paddr_t)-1;
    /* Access real MMIO without consuming RX bytes or changing UART setup. */
    ok &= bus_space_map(t, 0x1fe001e0, 8, 0, &uart) == 0;
    scratch = bus_space_read_1(t, uart, 7);
    bus_space_write_1(t, uart, 7, 0x5a);
    bus_space_barrier(t, uart, 7, 1, BUS_SPACE_BARRIER_WRITE);
    ok &= bus_space_read_1(t, uart, 7) == 0x5a;
    bus_space_write_1(t, uart, 7, 0xa5);
    ok &= bus_space_read_1(t, uart, 7) == 0xa5;
    bus_space_write_1(t, uart, 7, scratch);
    bus_space_unmap(t, uart, 8);
    bus_space_unmap(t, h, sizeof(bus_ram));
    csr_write(LA_CSR_DMW2, dmw2);
    __asm__ volatile("ibar 0" ::: "memory");
    return ok;
}
