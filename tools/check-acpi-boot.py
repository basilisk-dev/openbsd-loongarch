#!/usr/bin/env python3
"""Compile and exercise the kernel ACPI decoder, optionally with real tables."""
import argparse
import ctypes as C
import errno
import os
from pathlib import Path
import re
import runpy
import struct
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--tables', type=Path)
args = parser.parse_args()
class Core(C.Structure):
    _fields_ = [(name, C.c_uint32) for name in ('uid', 'id', 'flags')]
class Controller(C.Structure):
    _fields_ = [('type', C.c_uint8), ('cascade', C.c_uint8 * 8), ('node', C.c_uint8),
        ('address', C.c_uint64), ('node_map', C.c_uint64)] + [
        ('size', C.c_uint32), ('map', C.c_uint32 * 2)] + [
        (name, C.c_uint32) for name in ('start', 'count', 'id', 'gsi_base')]
class Topology(C.Structure):
    _fields_ = [(name, C.c_uint) for name in ('ncores', 'ncontrollers', 'unknown')] + [
        ('cores', Core * 64), ('controllers', Controller * 32)]
class Ecam(C.Structure):
    _fields_ = [('base', C.c_uint64), ('segment', C.c_uint16),
        ('first', C.c_uint8), ('last', C.c_uint8)]
class Pci(C.Structure):
    _fields_ = [('nentries', C.c_uint), ('entries', Ecam * 16)]
class Table(C.Structure):
    _fields_ = [('address', C.c_uint64), ('size', C.c_size_t)]
class Tables(C.Structure):
    _fields_ = [(name, Table) for name in ('root', 'madt', 'mcfg', 'fadt', 'spcr')]


def table(signature, entries):
    data = bytearray(44) + entries
    data[:4] = signature
    struct.pack_into('<I', data, 4, len(data))
    data[9] = -sum(data) & 255
    return bytes(data)


with tempfile.TemporaryDirectory(prefix='acpi-boot-') as directory:
    work = Path(directory)
    source = (root/'port/sys/arch/loongarch64/loongarch64/acpi_boot.c').read_text()
    source += (root/'port/sys/arch/loongarch64/loongarch64/acpi_find.c').read_text()
    source = re.sub(r'^#include .*\n', '', source, flags=re.M)
    header = (root/'port/sys/arch/loongarch64/include/acpi_boot.h').read_text()
    (work/'test.c').write_text('#include <stdint.h>\n#include <stddef.h>\n'
        '#include <string.h>\n#include <errno.h>\n' + header + source +
        '\nsize_t topology_size(void) { return sizeof(struct la_acpi_topology); }\n'
        'size_t pci_size(void) { return sizeof(struct la_acpi_pci); }\n')
    library = work/'test.so'
    subprocess.run([os.environ.get('CC', 'cc'), '-std=c99', '-O2', '-Wall',
        '-Wextra', '-Werror', '-shared', '-fPIC', str(work/'test.c'), '-o', str(library)], check=True)
    lib = C.CDLL(str(library))
    lib.topology_size.restype = lib.pci_size.restype = C.c_size_t
    assert lib.topology_size() == C.sizeof(Topology)
    assert lib.pci_size() == C.sizeof(Pci)
    mapper_type = C.CFUNCTYPE(C.c_void_p, C.c_void_p, C.c_uint64, C.c_size_t)
    lib.loongarch_acpi_find.argtypes = [C.c_uint64, mapper_type, C.c_void_p, C.POINTER(Tables)]
    lib.loongarch_acpi_efi_range.argtypes = [C.c_void_p, C.c_size_t, C.c_size_t, C.c_uint64, C.c_size_t]

    def firmware_table(signature, payload=b''):
        data = bytearray(36) + payload
        data[:4] = signature
        struct.pack_into('<I', data, 4, len(data))
        data[9] = -sum(data) & 255
        return bytes(data)

    def rsdp(root_address, xsdt=True):
        data = bytearray(36 if xsdt else 20)
        data[:8] = b'RSD PTR '
        if xsdt:
            data[15] = 2
            struct.pack_into('<IQ', data, 20, 36, root_address)
        else:
            struct.pack_into('<I', data, 16, root_address)
        data[8] = -sum(data[:20]) & 255
        if xsdt:
            data[32] = -sum(data) & 255
        return bytes(data)

    def discover(regions, expected=0, address=0x12000):
        buffers = {pa: C.create_string_buffer(data) for pa, data in regions.items()}
        @mapper_type
        def mapper(arg, pa, length):
            for base, data in regions.items():
                if base <= pa and pa + length <= base + len(data):
                    return C.addressof(buffers[base]) + pa - base
            return None
        result = Tables()
        ret = lib.loongarch_acpi_find(address, mapper, None, C.byref(result))
        assert ret == expected, ('discovery', ret, expected)
        return result

    # Deliberately noncontiguous tables, including an XSDT above 4 GiB.
    regions = {0x12000: rsdp(0x123400000),
        0x123400000: firmware_table(b'XSDT', struct.pack('<QQQ', 0x32000, 0x52000, 0x72000)),
        0x32000: table(b'APIC', b''), 0x52000: firmware_table(b'FACP'),
        0x72000: table(b'MCFG', b'')}
    found = discover(regions)
    assert found.madt.address == 0x32000 and found.mcfg.address == 0x72000
    legacy = {**regions, 0x12000: rsdp(0x22000, False),
        0x22000: firmware_table(b'RSDT', struct.pack('<II', 0x32000, 0x52000))}
    assert discover(legacy).mcfg.address == 0
    for pa in regions:
        broken = dict(regions)
        broken[pa] = regions[pa][:-1]
        discover(broken, errno.EINVAL)
    for at in (8, 32):
        bad = bytearray(regions[0x12000]); bad[at] ^= 1
        discover({**regions, 0x12000: bytes(bad)}, errno.EINVAL)
    bad = bytearray(regions[0x52000]); bad[9] ^= 1
    discover({**regions, 0x52000: bytes(bad)}, errno.EINVAL)
    for entries, error in (([0x32000, 0x32000, 0x52000], errno.EINVAL),
        ([0x32000], errno.ENOENT), ([0xfffffffffffffff0], errno.EINVAL),
        ([0x32000]*257, errno.E2BIG)):
        discover({**regions, 0x123400000: firmware_table(b'XSDT',
            b''.join(struct.pack('<Q', pa) for pa in entries))}, error)
    discover({**regions, 0x123400000: firmware_table(b'XSDT', b'x')}, errno.EINVAL)

    def descriptor(kind, start, pages):
        return struct.pack('<IIQQQQ', kind, 0, start, 0, pages, 0)
    def covered(data, pa, size, expected, stride=40):
        assert bool(lib.loongarch_acpi_efi_range(data, len(data), stride, pa, size)) == expected
    memory = descriptor(10, 0x13000, 1) + descriptor(9, 0x12000, 1)
    covered(memory, 0x12ff0, 32, True)
    covered(memory, 0x11ff0, 32, False)
    covered(memory, 0x13ff0, 32, False)
    covered(memory, 0x12000, 0, False)
    covered(memory[:-1], 0x12000, 20, False)
    covered(memory, 0xfffffffffffffff0, 32, False)
    covered(descriptor(7, 0x12000, 2), 0x12000, 20, False)
    covered(descriptor(9, 0x12001, 2), 0x12001, 20, False)
    covered(descriptor(9, 0x12000, 0xffffffffffffffff), 0x12000, 20, False)
    covered(descriptor(9, 0x12000, 1)+b'extension', 0x12000, 20, True, 49)
    print('ACPI_DISCOVERY_OK: bounded XSDT/RSDT discovery and retained EFI ranges')
    for name, output in [('madt', Topology), ('mcfg', Pci)]:
        f = getattr(lib, 'loongarch_acpi_'+name)
        f.argtypes = [C.c_void_p, C.c_size_t, C.POINTER(output)]
        f.restype = C.c_int

    def decode(name, data, expected=0):
        result = Topology() if name == 'madt' else Pci()
        ret = getattr(lib, 'loongarch_acpi_'+name)(data, len(data), C.byref(result))
        assert ret == expected, (name, len(data), ret, expected)
        return result

    core = bytes.fromhex('11 0f 01 07 00 00 00 03 00 00 00 01 00 00 00')
    sample = table(b'APIC', core)
    result = decode('madt', sample)
    assert result.ncores == 1
    assert (result.cores[0].uid, result.cores[0].id, result.cores[0].flags) == (7, 3, 1)
    for n in range(len(sample)):
        decode('madt', sample[:n], errno.EINVAL)
    for bad in (core[:-1], b'\x11\x00', b'\x11\x02', b'\x11', core+core):
        decode('madt', table(b'APIC', bad), errno.EINVAL)
    decode('madt', sample[:-1] + bytes([sample[-1]^1]), errno.EINVAL)
    decode('madt', table(b'APIC', core[:2]+b'\x02'+core[3:]), errno.EOPNOTSUPP)
    result = decode('madt', table(b'APIC', b'\x7f\x03\xab'+core))
    assert result.unknown == 1 and result.ncores == 1
    many = b''.join(struct.pack('<BBBIII',17,15,1,i,i,1) for i in range(65))
    decode('madt', table(b'APIC',many), errno.E2BIG)
    # Synthetic topology differs from both the physical host and QEMU.
    controllers = b''.join((
        struct.pack('<BBBQHBBII',18,23,1,0x12345000,128,4,5,0x55,0xaa),
        struct.pack('<BBBQH8B',19,21,1,0x22345000,256,*range(8)),
        struct.pack('<BBBBBQ',20,13,1,7,3,0x123),
        struct.pack('<BBBQII',21,19,1,0x32345000,128,64),
        struct.pack('<BBBQHHH',22,17,1,0x42345000,64,2,256),
        struct.pack('<BBBQHB',23,14,1,0x52345000,4096,11)))
    result = decode('madt',table(b'APIC',core+controllers))
    assert result.ncontrollers == 6
    assert list(result.controllers[0].cascade)[:2] == [4,5]
    assert list(result.controllers[0].map) == [0x55,0xaa]
    assert list(result.controllers[1].cascade) == list(range(8))
    assert (result.controllers[2].node,result.controllers[2].node_map)==(3,0x123)
    assert (result.controllers[3].start,result.controllers[3].count)==(128,64)
    assert (result.controllers[4].id,result.controllers[4].gsi_base)==(2,256)
    assert result.controllers[5].cascade[0] == 11
    for i in (0,1,3,4,5):
        assert result.controllers[i].address == (i if i<2 else i-1)*0x10000000+0x12345000
    decode('madt',table(b'APIC',struct.pack('<BBBQII',21,19,1,0,0xffffffff,2)),errno.EINVAL)
    allocation = struct.pack('<QHBBI',0xefe00000000,0,64,127,0)
    result = decode('mcfg',table(b'MCFG',allocation))
    assert result.nentries == 1 and result.entries[0].first == 64
    for bad in (allocation[:-1], allocation*2,
        struct.pack('<QHBBI',0x1001,0,0,1,0),
        struct.pack('<QHBBI',0,0,2,1,0),
        struct.pack('<QHBBI',0xfffffffffff00000,0,0,1,0)):
        decode('mcfg',table(b'MCFG',bad),errno.EINVAL)
    if args.tables:
        inventory = runpy.run_path(str(root/'tools/inspect-loongarch-acpi.py'))['inspect'](args.tables)
        topology = decode('madt',(args.tables/'APIC').read_bytes())
        cores = [e for e in inventory['madt']['entries'] if e['kind']=='core']
        assert topology.ncores == len(cores)
        for i,e in enumerate(cores):
            actual = topology.cores[i]
            assert (actual.uid,actual.id,actual.flags)==(e['processor_id'],e['core_id'],e['flags'])
        controllers = [e for e in inventory['madt']['entries'] if e['kind'] not in ('core','unknown')]
        assert topology.ncontrollers == len(controllers)
        for i,e in enumerate(controllers):
            actual = topology.controllers[i]
            for key in ('type','address','size','node','node_map','start','count','id','gsi_base'):
                if key in e: assert getattr(actual,key)==e[key],key
            if 'message_address' in e: assert actual.address==e['message_address']
            for j in range(8):
                key='cascade'+str(j)
                if key in e: assert actual.cascade[j]==e[key]
            if 'cascade' in e: assert actual.cascade[0]==e['cascade']
            for j in range(2):
                key='cascade_map'+str(j)
                if key in e: assert actual.map[j]==e[key]
        pci = decode('mcfg',(args.tables/'MCFG').read_bytes())
        assert pci.nentries == len(inventory['mcfg']['allocations'])
        for i,e in enumerate(inventory['mcfg']['allocations']):
            actual=pci.entries[i]
            assert (actual.base,actual.segment,actual.first,actual.last)==(e['base'],e['segment'],e['first_bus'],e['last_bus'])
        print('ACPI_BOOT_HOST_TABLES_OK:',topology.ncores,'cores,',topology.ncontrollers,'controllers,',pci.nentries,'ECAM allocations')
print('ACPI_BOOT_OK: actual kernel decoder compiled; valid and malformed table cases passed')
