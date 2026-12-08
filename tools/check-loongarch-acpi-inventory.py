#!/usr/bin/env python3
"""Exercise firmware inventory bounds without touching live firmware."""
from pathlib import Path
import runpy
import struct
import tempfile

api = runpy.run_path(str(Path(__file__).with_name('inspect-loongarch-acpi.py')))

def rejects(function, *args):
    try:
        function(*args)
    except ValueError:
        return
    raise AssertionError('malformed input accepted')

# Hand-encoded ACPI 6.5 Core PIC: version 1, processor 7, core 3, enabled.
core = bytes.fromhex('11 0f 01 07 00 00 00 03 00 00 00 01 00 00 00')
header = bytes(44)
entry = api['madt'](header + core)[0]
assert (entry['processor_id'], entry['core_id'], entry['enabled']) == (7, 3, True)
rejects(api['madt'], header + core[:-1])
rejects(api['madt'], header + b'\x11\x00')
rejects(api['madt'], header + b'\x11\x02')
rejects(api['madt'], header + b'\x11')
rejects(api['madt'], header + core + core)
unknown = api['madt'](header + b'\x7f\x03\xab')[0]
assert unknown['kind'] == 'unknown' and unknown['raw_hex'] == '7f03ab'
allocation = struct.pack('<QHBBI', 0xefe00000000, 0, 64, 127, 0)
window = api['mcfg'](header + allocation)[0]
assert window['mapped_start'] == 0xefe04000000
assert window['mapped_end_exclusive'] == 0xefe08000000
rejects(api['mcfg'], header + allocation[:-1])
rejects(api['mcfg'], header + allocation + allocation)
rejects(api['mcfg'], header + struct.pack('<QHBBI', 0x1001, 0, 0, 1, 0))
rejects(api['mcfg'], header + struct.pack('<QHBBI', 0, 0, 2, 1, 0))
rejects(api['mcfg'], header + struct.pack('<QHBBI', 0xfffffffffff00000, 0, 0, 1, 0))
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / 'APIC'
    data = bytearray(header + core)
    data[:4] = b'APIC'
    struct.pack_into('<I', data, 4, len(data))
    data[9] = -sum(data) & 255
    path.write_bytes(data)
    assert api['table'](path, b'APIC')[0] == data
    rejects(api['table'], path, b'MCFG')
    data[-1] ^= 1
    path.write_bytes(data)
    rejects(api['table'], path, b'APIC')
    path.write_bytes(data[:-1])
    rejects(api['table'], path, b'APIC')
print('ACPI_INVENTORY_OK: known/unknown records, bounds, checksum, duplicate CPUs and ECAM ranges')
