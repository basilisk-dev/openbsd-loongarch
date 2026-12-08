#!/usr/bin/env python3
"""Exercise the actual PCI memory BAR decoder with 32/64-bit USB BARs."""
from pathlib import Path
import os
import subprocess
import tempfile
root = Path(__file__).resolve().parent.parent
source = (root/'port/sys/dev/pci/pci_map.c').read_text()
start = source.index('int\nobsd_pci_mem_find(')
end = source.index('int\npci_mapreg_probe(', start)
code = r'''
#include <sys/types.h>
#include <stdint.h>
#include <errno.h>
#include <stdlib.h>
#include <assert.h>
#define __packed __attribute__((packed))
#include <dev/pci/pcireg.h>
typedef uint32_t pcireg_t;
typedef unsigned long pci_chipset_tag_t;
typedef unsigned long pcitag_t;
typedef uint64_t bus_addr_t;
typedef uint64_t bus_size_t;
#define BUS_SPACE_MAP_PREFETCHABLE 1
#define panic(...) abort()
static pcireg_t values[64], masks[64];
static int splhigh(void) { return 0; }
static void splx(int s) { (void)s; }
static pcireg_t pci_conf_read(pci_chipset_tag_t pc, pcitag_t tag, int reg) {
 (void)pc; (void)tag;
 return values[reg/4] == 0xffffffff || values[reg/4] == PCI_MAPREG_MEM_ADDR_MASK ? masks[reg/4] : values[reg/4];
}
static void pci_conf_write(pci_chipset_tag_t pc, pcitag_t tag, int reg, pcireg_t value) {
 (void)pc; (void)tag; values[reg/4] = value;
}
'''
code += source[start:end]
code += r'''
int main(void) {
 bus_addr_t base = 0;
 bus_size_t size = 0;
 int flags;
 values[1] = PCI_COMMAND_MEM_ENABLE;
 values[4] = 0x31158004; values[5] = 0x80;
 masks[4] = 0xffff8004; masks[5] = 0xffffffff;
 /* Old frontend explicitly requests a 32-bit BAR and must fail. */
 assert(obsd_pci_mem_find(0,0,0x10,PCI_MAPREG_TYPE_MEM,&base,&size,&flags) == EINVAL);
 /* Querying the hardware type preserves both high address and region size. */
 assert(obsd_pci_mem_find(0,0,0x10,pci_mapreg_type(0,0,0x10),&base,&size,&flags) == 0);
 assert(base == 0x8031158000ULL && size == 0x8000);
 assert(values[1] == PCI_COMMAND_MEM_ENABLE && values[4] == 0x31158004 && values[5] == 0x80);
 values[4] = 0x40000000; masks[4] = 0xfffff000;
 assert(obsd_pci_mem_find(0,0,0x10,pci_mapreg_type(0,0,0x10),&base,&size,&flags) == 0);
 assert(base == 0x40000000 && size == 0x1000);
 return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='usb-bars-') as tmp:
    path = Path(tmp)
    code = code.replace('#include <dev/pci/pcireg.h>', '#include "'+str(root/'upstream/openbsd-8.0/sys/dev/pci/pcireg.h')+'"')
    (path/'test.c').write_text(code)
    subprocess.run([os.environ.get('CC','cc'),'-Wall','-Wextra','-Werror','-Wno-sign-compare',
                    str(path/'test.c'),
                    '-o',str(path/'test')],check=True)
    subprocess.run([path/'test'],check=True)
print('USB_PCI_BARS_OK: actual mapper rejects old 32-bit request, accepts hardware 64-bit type and preserves 32-bit support')
