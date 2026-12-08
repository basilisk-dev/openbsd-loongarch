#!/usr/bin/env python3
"""Run the actual EHCI firmware-handoff walker against malformed PCI lists."""
from pathlib import Path
import os
import subprocess
import tempfile
root = Path(__file__).resolve().parent.parent
source = (root/'port/sys/dev/pci/ehci_pci.c').read_text()
a = source.index('void\nehci_pci_takecontroller(')
b = source.index('\nint\nehci_sb700_match(',a)
header = r'''
#include <sys/types.h>
#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#define EHCI_HCCPARAMS 8
#define EHCI_HCC_EECP(x) (((x)>>8)&255)
#define EHCI_EECP_NEXT(x) (((x)>>8)&255)
#define EHCI_EECP_ID(x) ((x)&255)
#define EHCI_EC_LEGSUP 1
#define EHCI_LEGSUP_BIOSOWNED 0x10000
#define EHCI_LEGSUP_OSOWNED 0x1000000
#define DPRINTF(x)
static unsigned int caps, regs[64], reads, writes, delays;
struct ehci_pci_softc {
 struct { struct { struct { char *dv_xname; } bdev; } sc_bus; } sc;
 int sc_pc, sc_tag;
};
#define EREAD4(sc,reg) (caps)
#define DELAY(us) (delays++)
static unsigned int pci_conf_read(int pc, int tag, int reg) {
 (void)pc; (void)tag;
 assert(reg >= 0x40 && reg <= 0xfc && !(reg & 3));
 assert(++reads <= 5100);
 return regs[reg/4];
}
static void pci_conf_write(int pc, int tag, int reg, unsigned int value) {
 (void)pc; (void)tag; writes++; regs[reg/4] = value;
}
static void reset(unsigned int first) {
 for (int i=0;i<64;i++) regs[i]=0;
 reads=writes=delays=0; caps=first<<8;
}
'''
main = r'''
int main(void) {
 struct ehci_pci_softc sc = { .sc.sc_bus.bdev.dv_xname="test-ehci" };
 reset(0); ehci_pci_takecontroller(&sc,0); assert(reads==0);
 reset(0x40); regs[16]=0xffffffff;
 ehci_pci_takecontroller(&sc,0); assert(reads==1 && writes==0);
 reset(0xff); ehci_pci_takecontroller(&sc,0); assert(reads==0);
 reset(0x20); ehci_pci_takecontroller(&sc,0); assert(reads==0);
 reset(0x40); regs[16]=0x4002;
 ehci_pci_takecontroller(&sc,0); assert(reads==1);
 reset(0x40); regs[16]=0x4402; regs[17]=0x4002;
 ehci_pci_takecontroller(&sc,0); assert(reads==2);
 reset(0x40); regs[16]=0x4402; regs[17]=1;
 ehci_pci_takecontroller(&sc,0); assert(reads==2 && writes==0);
 reset(0x40); regs[16]=EHCI_LEGSUP_BIOSOWNED|1;
 ehci_pci_takecontroller(&sc,1);
 assert(reads==5001 && writes==1 && delays==5000);
 assert(regs[16]&EHCI_LEGSUP_OSOWNED);
 return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='ehci-handoff-') as tmp:
    path=Path(tmp)
    (path/'test.c').write_text(header+source[a:b]+main)
    subprocess.run([os.environ.get('CC','cc'),'-Wall','-Wextra','-Werror',
                    str(path/'test.c'),'-o',str(path/'test')],check=True)
    subprocess.run([path/'test'],check=True,timeout=5)
print('EHCI_HANDOFF_OK: absent/all-ones/unaligned/low/cyclic/valid lists and bounded BIOS timeout')
