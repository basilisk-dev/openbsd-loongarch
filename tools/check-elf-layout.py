#!/usr/bin/env python3
"""Check LoongArch dynamic image layout constraints needed by OpenBSD exec."""
from pathlib import Path
import struct
import sys
for filename in sys.argv[1:]:
    data = Path(filename).read_bytes()
    assert data[:6] == b'\x7fELF\x02\x01', filename
    assert struct.unpack_from('<H', data, 18)[0] == 258, filename
    offset = struct.unpack_from('<Q', data, 32)[0]
    size, count = struct.unpack_from('<HH', data, 54)
    assert size == 56, filename
    headers = [struct.unpack_from('<IIQQQQQQ', data, offset+i*size) for i in range(count)]
    loads = [(i,p) for i,p in enumerate(headers) if p[0] == 1]
    assert loads, filename
    for _, p in loads:
        assert p[1] & 3 != 3, f'{filename}: writable executable LOAD'
    for i, p in enumerate(headers):
        if p[0] in (2, 0x6474e552):  # DYNAMIC and GNU_RELRO
            assert i > max(index for index,_ in loads), f'{filename}: LOAD must precede DYNAMIC/RELRO'
        if p[0] == 0x6474e552 and p[6]:
            assert any(q[3] <= p[3] and p[3]+p[6] <= q[3]+q[6] and q[1] & 2
                       for _,q in loads), f'{filename}: RELRO outside writable LOAD'
    assert any(p[0] == 0x6474e552 and p[6] for p in headers), f'{filename}: missing RELRO'
print('PASS: dynamic ELF layout: load order, RELRO containment, no writable executable LOAD')
