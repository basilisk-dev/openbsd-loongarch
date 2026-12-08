#!/usr/bin/env python3
"""Run the actual ACPI PM mapping code with mocked bus mappings (no hardware I/O)."""
import argparse
import ctypes as C
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--fadt', type=Path, help='also check a captured FADT with extended-only PM blocks')
args = parser.parse_args()
reg = (root/'upstream/openbsd-8.0/sys/dev/acpi/acpireg.h').read_text()
var = (root/'upstream/openbsd-8.0/sys/dev/acpi/acpivar.h').read_text()
source = (root/'port/sys/dev/acpi/acpi.c').read_text()

def declaration(text, name, ending):
    start = text.index('struct ' + name + ' {')
    end = text.index(ending, start) + len(ending)
    return text[start:end] + '\n'

preamble = '''#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define __packed __attribute__((packed))
#define min(a,b) ((a)<(b)?(a):(b))
#define dnprintf(...) ((void)0)
#define DEVNAME(sc) "test"
typedef uint64_t bus_addr_t;
typedef uint64_t bus_size_t;
typedef uint64_t bus_space_handle_t;
'''
for name in ('acpi_table_header', 'acpi_gas', 'acpi_fadt'):
    preamble += declaration(reg, name, '} __packed;')
preamble += '\n'.join(line for line in var.splitlines() if line.startswith('#define ACPIREG_'))+'\n'
preamble += declaration(var, 'acpi_reg_map', '};')
preamble += '''struct acpi_softc {
 struct acpi_fadt *sc_fadt;
 int sc_iot;
 struct acpi_reg_map sc_pmregs[ACPIREG_MAXREG];
};
static int fail_map;
static int bus_space_map(int tag, uint64_t address, uint64_t size,
 int flags, uint64_t *handle) {
 (void)tag; (void)size; (void)flags;
 if (fail_map) return 1;
 *handle = address;
 return 0;
}
'''
start = source.index('static unsigned int\nacpi_pm_access(')
end = source.index('\nvoid\nacpi_unmap_pmregs(', start)
body = source[start:end]
wrapper = '''
int check(const void *bytes, unsigned int length, int index, int fail,
 uint64_t *result) {
 struct acpi_fadt fadt = {0};
 struct acpi_softc sc = { .sc_fadt = &fadt };
 if (length > sizeof(fadt) || index >= ACPIREG_MAXREG) return -1;
 memcpy(&fadt, bytes, length);
 fail_map = fail;
 acpi_map_pmregs(&sc);
 result[0] = sc.sc_pmregs[index].ioh;
 result[1] = sc.sc_pmregs[index].size;
 result[2] = sc.sc_pmregs[index].access;
 return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='acpi-pm-') as tmp:
    tmp = Path(tmp)
    (tmp/'test.c').write_text(preamble + body + wrapper)
    subprocess.run([os.environ.get('CC','cc'), '-O2', '-Wall', '-Wextra', '-Werror',
                    '-shared', '-fPIC', str(tmp/'test.c'), '-o', str(tmp/'test.so')], check=True)
    lib = C.CDLL(str(tmp/'test.so'))
    lib.check.argtypes = [C.c_void_p, C.c_uint, C.c_int, C.c_int, C.POINTER(C.c_uint64)]
    def check(table, index, expected, fail=0):
        result = (C.c_uint64 * 3)()
        assert lib.check(bytes(table), len(table), index, fail, result) == 0
        assert tuple(result) == expected, (index, tuple(result), expected)
    table = bytearray(268)
    table[8] = 3
    table[88:94] = bytes([8,4,0,4,8,0])
    for offset, width, address in ((148,64,0x10000),(172,32,0x20000),(220,64,0x30000)):
        struct.pack_into('<BBBBQ', table, offset, 0, width, 0, 0, address)
    check(table, 0, (0x10000,4,4))
    check(table, 1, (0x10004,4,4))
    check(table, 2, (0x20000,4,4))
    check(table, 8, (0x30000,4,1))
    check(table, 9, (0x30004,4,1))
    for encoded, expected in ((1,1),(2,2),(3,4),(4,4)):
        table[175] = encoded
        check(table, 2, (0x20000,4,expected))
    table[175] = 255
    check(table, 2, (0,0,0))
    table[175] = 0
    check(table, 2, (0,0,0), fail=1)
    # Legacy blocks retain their word access even with longer block lengths.
    struct.pack_into('<I', table, 64, 0x40000)
    check(table, 2, (0x40000,4,2))
    # Pre-extended FADT revisions must not reuse an earlier register address.
    table[8] = 1
    struct.pack_into('<I', table, 56, 0x50000)
    check(table, 3, (0,0,0))
    if args.fadt:
        data = args.fadt.read_bytes()
        assert data[:4] == b'FACP' and sum(data) % 256 == 0
        assert len(data) >= 244 and data[8] >= 3
        assert struct.unpack_from('<IIII', data, 56) == (0,0,0,0)
        evt = struct.unpack_from('<Q', data, 152)[0]
        cnt = struct.unpack_from('<Q', data, 176)[0]
        assert data[151] == data[175] == 0
        check(data, 0, (evt,data[88]//2,min(data[88]//2,4)))
        check(data, 1, (evt+data[88]//2,data[88]//2,min(data[88]//2,4)))
        check(data, 2, (cnt,data[89],min(data[89],4)))
        print('ACPI_PM_FADT_OK: captured extended PM blocks retain full control width')
print('ACPI_PM_OK: actual mapping code, GAS widths, legacy blocks and map failures')
