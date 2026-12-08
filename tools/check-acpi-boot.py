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


def table(signature, entries):
    data = bytearray(44) + entries
    data[:4] = signature
    struct.pack_into('<I', data, 4, len(data))
    data[9] = -sum(data) & 255
    return bytes(data)


with tempfile.TemporaryDirectory(prefix='acpi-boot-') as directory:
    work = Path(directory)
    source = (root/'port/sys/arch/loongarch64/loongarch64/acpi_boot.c').read_text()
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
