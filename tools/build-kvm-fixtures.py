#!/usr/bin/env python3
"""Generate synthetic LoongArch kcore fixtures; these are not kernel dumps."""
from pathlib import Path
import struct
import sys
out = Path(sys.argv[1])
mid = 162
magic = lambda m, f: struct.pack('>I', m | mid << 16 | f << 26)
hdr = magic(0x8fca, 0) + struct.pack('<HHI', 16, 8, 2) + bytes(4)
cpu = bytearray(struct.pack('<IIQII', 1, 12, 0x1000, 2, 0) +
    struct.pack('<QQQQ', 0x1000, 0x5000, 0x80000000, 0x1000) + bytes(16 * 30))
ram = bytearray(6 * 4096)
va = 0xffff800000200000
for level, table in ((3, 0), (2, 1), (1, 2)):
    index = (va >> (12 + 9 * level)) & 511
    struct.pack_into('<Q', ram, table * 4096 + index * 8, (table + 2) * 4096)
struct.pack_into('<QQQ', ram, 3 * 4096, 0x5100, 0x80000101, 0x5001)
ram[4*4096:5*4096] = b'A' * 4096
ram[5*4096:] = b'B' * 4096
prefix = hdr + magic(0x8fac, 1) + struct.pack('<I', len(cpu))
suffix = magic(0x8fac, 2) + struct.pack('<I', len(ram))
valid = prefix + cpu + suffix + ram
(out/'kvm-valid.core').write_bytes(valid)
(out/'kvm-truncated.core').write_bytes(valid[:-4096])
for i in range(4):
    bad = bytearray(cpu)
    if i == 0: struct.pack_into('<I', bad, 0, 99)  # unknown format
    if i == 1: struct.pack_into('<Q', bad, 8, 0x1001)  # misaligned page directory
    if i == 2: struct.pack_into('<I', bad, 16, 33)  # excessive RAM segment count
    if i == 3: struct.pack_into('<Q', bad, 40, 0x2000)  # overlapping RAM segments
    (out/f'kvm-invalid{i}.core').write_bytes(prefix + bad + suffix + ram)
