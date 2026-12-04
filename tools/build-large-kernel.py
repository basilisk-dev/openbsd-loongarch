#!/usr/bin/env python3
"""Link a padded kernel to exercise entry mappings beyond the old 8 MiB cap."""
from pathlib import Path
import struct
import subprocess

root = Path(__file__).resolve().parent.parent
out = root / 'build/entry-large'
out.mkdir(exist_ok=True)
padding = out / 'padding.S'
padding.write_text('.section .data,"aw",@progbits\n.balign 4096\n.space 16 * 1024 * 1024\n')
subprocess.run(['clang', '--target=loongarch64-unknown-openbsd', '-c',
                str(padding), '-o', str(out / 'padding.o')], check=True)
kernel = out / 'bsd'
subprocess.run(['ld.lld', '-m', 'elf64loongarch', '-X', '--no-relax', '-T',
                str(root / 'port/sys/arch/loongarch64/conf/kern.ldscript'),
                str(root / 'build/kernel/BRINGUP/kernel-core.o'),
                str(out / 'padding.o'), '-o', str(kernel)], check=True)
data = kernel.read_bytes()
assert data[:7] == b'\x7fELF\x02\x01\x01'
offset = struct.unpack_from('<Q', data, 32)[0]
entry_size, count = struct.unpack_from('<HH', data, 54)
assert entry_size == 56
ends = []
for index in range(count):
    kind, flags, file_offset, va, pa, file_size, memory_size, alignment = \
        struct.unpack_from('<IIQQQQQQ', data, offset + index * entry_size)
    if kind == 1:
        ends.append(pa + memory_size)
assert 0x1000000 < max(ends) <= 0x2000000, ends
print(f'LARGE_KERNEL_READY: physical image ends at {max(ends):#x}: {kernel}')
