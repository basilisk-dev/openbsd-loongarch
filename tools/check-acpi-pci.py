#!/usr/bin/env python3
"""Check actual ACPI PCI address translation and interrupt routing without I/O."""
import ctypes as C
import errno
import os
from pathlib import Path
import subprocess
import struct
import tempfile
root = Path(__file__).resolve().parent.parent
source = (root/'port/sys/arch/loongarch64/loongarch64/acpipci.c').read_text()
a = source.index('static int\nacpipci_conf_offset(')
b = source.index('\npcireg_t\nacpipci_conf_read(', a)
preamble = '''#include <stdint.h>
#include <errno.h>
typedef uint64_t pcitag_t;
typedef uint64_t bus_size_t;
#define PCIE_CONFIG_SPACE_SIZE 4096
struct acpipci_mcfg { unsigned int am_min_bus, am_max_bus; int am_loongson; };
'''
wrapper = '''int check(unsigned int first, unsigned int last, int loongson,
 uint64_t tag, int reg, uint64_t *result) {
 struct acpipci_mcfg am = { first, last, loongson };
 return acpipci_conf_offset(&am, tag, reg, result);
}
'''
dsdt = (root/'upstream/openbsd-8.0/sys/dev/acpi/dsdt.h').read_text()
resources = dsdt[dsdt.index('#define SRT_IRQ2'):dsdt.index('int\t\t\taml_print_resource')]
route_start = source.index('struct acpipci_link_irq {')
route_end = source.index('static int\nacpipci_intr_link(', route_start)
routing = source[route_start:route_end]
preamble += """#include <string.h>
#include <strings.h>
#include <limits.h>
#include <endian.h>
#define __packed __attribute__((packed))
#define letoh16 le16toh
#define letoh32 le32toh
""" + resources
wrapper += """int route(const void *bytes, unsigned int length, unsigned int wanted,
 int index, int *result) {
 union acpi_resource resource = {0};
 struct acpipci_link_irq link = { .index = wanted, .irq = -1 };
 if (length > sizeof(resource)) return -1;
 memcpy(&resource, bytes, length);
 acpipci_getirq(index, &resource, &link);
 result[0] = link.irq; result[1] = link.flags;
 return 0;
}
"""
window_start = source.index('static int\nacpipci_mem_window(')
window_end = source.index('int\nacpipci_parse_resources(', window_start)
preamble += "typedef unsigned long u_long;\n"
wrapper += source[window_start:window_end] + """
int window(unsigned long prefix, unsigned long *min, unsigned long len,
 unsigned long *tra) { return acpipci_mem_window(prefix, min, len, tra); }
"""
with tempfile.TemporaryDirectory(prefix='acpi-pci-') as tmp:
    tmp = Path(tmp)
    (tmp/'test.c').write_text(preamble+source[a:b]+routing+wrapper)
    subprocess.run([os.environ.get('CC','cc'),'-O2','-Wall','-Wextra','-Werror',
                    '-shared','-fPIC',str(tmp/'test.c'),'-o',str(tmp/'test.so')],check=True)
    lib = C.CDLL(str(tmp/'test.so'))
    lib.window.argtypes = [C.c_ulong,C.POINTER(C.c_ulong),C.c_ulong,C.POINTER(C.c_ulong)]
    def window(prefix, base, length, translation, expected):
        base, translation = C.c_ulong(base), C.c_ulong(translation)
        result = lib.window(prefix,C.byref(base),length,C.byref(translation))
        if expected is None:
            assert result == errno.EINVAL
        else:
            assert result == 0 and (base.value,translation.value) == expected
    # Captured host _CRS: CPU e80...efc, while BARs read back 80...fc.
    window(0xe0000000000,0xe8000000000,0x7d00000000,0,(0x8000000000,0xe0000000000))
    window(0xe0000000000,0x30000000,0x50000000,0,(0x30000000,0xe0000000000))
    # Another node prefix; neither address is a board-specific constant in C.
    window(0xa0000000000,0xa8000000000,0x100000,0,(0x8000000000,0xa0000000000))
    window(0,0xe8000000000,0x100000,0,(0xe8000000000,0))
    window(0xe0000000000,0x80000000,0x100000,0x100000000,(0x80000000,0x100000000))
    window(0xe0000000000,0xe8000000000,0x20000000000,0,None)
    print('ACPI_PCI_WINDOWS_OK: legacy host prefixes, explicit translations, range rejection')
    lib.check.argtypes = [C.c_uint,C.c_uint,C.c_int,C.c_uint64,C.c_int,C.POINTER(C.c_uint64)]
    def check(loongson, bus, dev, function, reg, expected, first=0, last=255):
        offset = C.c_uint64(0xffffffffffffffff)
        status = lib.check(first,last,loongson,(bus<<20)|(dev<<15)|(function<<12),reg,C.byref(offset))
        if expected is None:
            assert status in (errno.EINVAL,errno.ENXIO)
            assert offset.value == 0xffffffffffffffff
        else:
            assert status == 0 and offset.value == expected, (status,hex(offset.value),hex(expected))
    check(0,0,0,0,0,0)
    check(0,255,31,7,4092,0x0ffffffc)
    check(0,64,2,1,0x100,0x04011100,first=64,last=127)
    check(0,63,0,0,0,None,first=64,last=127)
    check(0,128,0,0,0,None,first=64,last=127)
    check(1,0,5,2,0xabc,0x0a002abc)
    check(1,1,5,2,0xabc,0x1a012abc)
    check(1,255,31,7,4092,0x1ffffffc)
    check(1,0,9,1,0,None)
    check(1,0,20,7,0,None)
    check(1,1,9,1,0,0x10014900)
    for mode in (0,1):
        for reg in (-4,1,4096):
            check(mode,0,0,0,reg,None)
        check(mode,256,0,0,0,None)
    lib.route.argtypes = [C.c_void_p,C.c_uint,C.c_uint,C.c_int,C.POINTER(C.c_int)]
    def route(data, wanted, index, irq, flags):
        result = (C.c_int * 2)()
        assert lib.route(data,len(data),wanted,index,result) == 0
        assert tuple(result) == (irq,flags), tuple(result)
    extended = struct.pack('<BHBBI',0x89,6,4,1,111)
    route(extended,2,0,-1,0)
    route(extended,2,2,111,4)
    route(struct.pack('<BHBBI',0x89,6,2,1,66),0,0,66,2)
    route(struct.pack('<BHBBI',0x89,6,4,0,111),0,0,-1,0)
    route(struct.pack('<BHBBI',0x89,6,4,1,0xffffffff),0,0,-1,0)
    route(struct.pack('<BH',0x22,1<<5),0,0,5,2)
    route(struct.pack('<BHB',0x23,1<<7,8),0,0,7,4)
    route(struct.pack('<BHB',0x23,3,8),0,0,-1,0)
    route(struct.pack('<BHB',0x23,0,8),0,0,-1,0)
print('ACPI_PCI_ROUTING_OK: actual link decoder, source indices, polarity and trigger mode')
print('ACPI_PCI_OK: actual ECAM/CFG1 translator, extended registers and range rejection')

# Exercise the complete _PRT selection path, including the default for direct
# GSIs. The link-resource byte decoder above separately checks firmware flags.
map_start = source.index('int\nacpipci_intr_map(')
map_end = source.index('\nconst char *\nacpipci_intr_string(', map_start)
map_harness = r'''
#include <assert.h>
#include <stdint.h>
#include <limits.h>
#include <stddef.h>
#define AML_OBJTYPE_INTEGER 1
#define AML_OBJTYPE_PACKAGE 4
#define LR_EXTIRQ_POLARITY 4
#define PCI_INTX 0
#define ACPI_ADR_PCIDEV(addr) ((uint16_t)((addr) >> 16))
#define ACPI_ADR_PCIFUN(addr) ((uint16_t)(addr))
struct aml_node { int unused; };
struct aml_value { int type, length; uint64_t v_integer; struct aml_value **v_package; };
struct acpipci_softc { void *sc_acpi; struct aml_node *sc_node; };
struct chipset { struct acpipci_softc *pc_intr_v; };
struct pci_attach_args {
 struct chipset *pa_pc; int pa_intrpin, pa_device;
 uint64_t *pa_bridgetag, pa_tag; void *pa_dmat;
};
typedef struct {
 struct chipset *ih_pc; uint64_t ih_tag; int ih_intrpin, ih_intrflags, ih_type;
 void *ih_dmat;
} pci_intr_handle_t;
static struct aml_value table;
static int link_flags, link_irq;
static int acpipci_intr_swizzle(struct pci_attach_args *pa, pci_intr_handle_t *ih) { return -1; }
static struct aml_node *acpi_find_pci(struct chipset *pc, uint64_t tag) { return NULL; }
static int aml_evalname(void *acpi, struct aml_node *node, const char *name,
 int n, void *args, struct aml_value *res) { *res = table; return 0; }
static void aml_freevalue(struct aml_value *value) {}
static int acpipci_intr_link(struct acpipci_softc *sc, struct aml_node *node,
 struct aml_value *value, int index, int *flags) { *flags = link_flags; return link_irq; }
'''
map_main = r'''
int main(void) {
 struct aml_value fields[4] = {
  { .type = AML_OBJTYPE_INTEGER, .v_integer = 0x4ffff },
  { .type = AML_OBJTYPE_INTEGER, .v_integer = 1 },
  { .type = AML_OBJTYPE_INTEGER, .v_integer = 0 },
  { .type = AML_OBJTYPE_INTEGER, .v_integer = 112 }
 };
 struct aml_value *items[] = { &fields[0], &fields[1], &fields[2], &fields[3] };
 struct aml_value entry = { .type = AML_OBJTYPE_PACKAGE, .length = 4, .v_package = items };
 struct aml_value *entries[] = { &entry };
 struct acpipci_softc sc = {0};
 struct chipset pc = { .pc_intr_v = &sc };
 struct pci_attach_args pa = { .pa_pc = &pc, .pa_device = 4, .pa_intrpin = 2, .pa_tag = 123 };
 pci_intr_handle_t ih;
 table = (struct aml_value){ .type = AML_OBJTYPE_PACKAGE, .length = 1, .v_package = entries };
 /* Captured desktop EHCI direct GSI: LPIC must receive level/high. */
 assert(acpipci_intr_map(&pa, &ih) == 0);
 assert(ih.ih_intrpin == 112 && ih.ih_intrflags == 0 && ih.ih_tag == 123);
 /* The default also applies to other pins/GSIs and is not board-specific. */
 pa.pa_intrpin = 4; fields[1].v_integer = 3; fields[3].v_integer = 86;
 assert(acpipci_intr_map(&pa, &ih) == 0 && ih.ih_intrpin == 86 && ih.ih_intrflags == 0);
 fields[2].type = 2; link_irq = 115;
 for (link_flags = 0; link_flags <= 6; link_flags += 2) {
  assert(acpipci_intr_map(&pa, &ih) == 0);
  assert(ih.ih_intrpin == 115 && ih.ih_intrflags == link_flags);
 }
 link_irq = -1; assert(acpipci_intr_map(&pa, &ih) == -1);
 fields[2].type = AML_OBJTYPE_INTEGER; fields[2].v_integer = 1;
 assert(acpipci_intr_map(&pa, &ih) == -1);
 fields[2].v_integer = 0; fields[3].v_integer = UINT64_MAX;
 assert(acpipci_intr_map(&pa, &ih) == -1);
 fields[3].v_integer = 86; pa.pa_intrpin = 2;
 assert(acpipci_intr_map(&pa, &ih) == -1);
 return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='acpi-prt-') as tmp:
    tmp = Path(tmp)
    (tmp/'test.c').write_text(map_harness + source[map_start:map_end] + map_main)
    subprocess.run([os.environ.get('CC', 'cc'), '-O2', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-parameter', '-Wno-sign-compare', str(tmp/'test.c'),
                    '-o', str(tmp/'test')], check=True)
    subprocess.run([str(tmp/'test')], check=True)
print('ACPI_PCI_PRT_OK: direct LPIC level/high, explicit link flags, invalid routes rejected')

# FADT SCI has no explicit resource flags: use the LoongArch level/high default.
# Explicit flags supplied for other ACPI devices must still reach the controller.
md = (root/'port/sys/arch/loongarch64/loongarch64/acpi_machdep.c').read_text()
md = md[md.index('void\nacpi_attach_machdep('):md.index('void\nacpi_intr_disestablish(')]
sci_harness = r'''
#include <assert.h>
#include <stdio.h>
#define LR_EXTIRQ_MODE 2
#define LR_EXTIRQ_POLARITY 4
#define IPL_BIO 5
struct fadt { int sci_int; };
struct acpi_softc {
 int sc_hw_reduced;
 struct fadt *sc_fadt;
 void *sc_interrupt;
 struct { const char *dv_xname; } sc_dev;
};
static unsigned calls;
static int got_irq, got_edge, got_low;
static int acpi_interrupt(void *arg) { (void)arg; return 1; }
static void *loongarch_intc_establish_gsi(int irq, int edge, int low, int level,
 int (*func)(void *), void *arg) {
 assert(level == IPL_BIO && func == acpi_interrupt && arg != NULL);
 calls++; got_irq = irq; got_edge = edge; got_low = low; return arg;
}
void *acpi_intr_establish(int, int, int, int (*)(void *), void *, const char *);
'''
sci_main = r'''
int main(void) {
 struct fadt fadt = { .sci_int = 111 };
 struct acpi_softc sc = { .sc_fadt = &fadt, .sc_dev = { "acpi-test" } };
 acpi_attach_machdep(&sc);
 assert(calls == 1 && sc.sc_interrupt == &sc && got_irq == 111 && !got_edge && !got_low);
 sc.sc_hw_reduced = 1; acpi_attach_machdep(&sc); assert(calls == 1);
 for (int flags = 0; flags <= 6; flags += 2) {
  assert(acpi_intr_establish(72, flags, IPL_BIO, acpi_interrupt, &sc, "uart") == &sc);
  assert(got_irq == 72 && got_edge == !!(flags & 2) && got_low == !!(flags & 4));
 }
 return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='acpi-sci-') as tmp:
    tmp = Path(tmp)
    (tmp/'test.c').write_text(sci_harness + md + sci_main)
    subprocess.run([os.environ.get('CC', 'cc'), '-O2', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-parameter', str(tmp/'test.c'), '-o', str(tmp/'test')], check=True)
    subprocess.run([str(tmp/'test')], check=True)
print('ACPI_SCI_OK: FADT number, level/high default, reduced-hardware skip, explicit flags preserved')
