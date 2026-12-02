#!/usr/bin/env python3
"""Verify the linked kernel reaches root selection with discovered RAM."""
from pathlib import Path
import struct
import subprocess
import sys

root = Path(__file__).resolve().parent.parent
kernel = root / "build/kernel/BRINGUP/bsd"
data = kernel.read_bytes()
assert data[:7] == b"\x7fELF\x02\x01\x01"
assert struct.unpack_from("<HH", data, 16) == (2, 258)
entry, phoff = struct.unpack_from("<QQ", data, 24)
phsize, phnum = struct.unpack_from("<HH", data, 54)
assert entry == 0x200000
loads = []
for i in range(phnum):
    kind, flags, off, va, pa, filesz, memsz, align = struct.unpack_from(
        "<IIQQQQQQ", data, phoff + i * phsize)
    if kind != 1:
        continue
    assert va - pa == 0xffff800000000000
    assert pa >= 0x200000 and pa + memsz <= 0x2000000
    assert filesz <= memsz and off + filesz <= len(data)
    assert flags & 3 != 3, "writable executable load segment"
    loads.append((pa, pa + memsz, flags))
assert len(loads) == 3 and loads[0][2] == 5, loads
assert all(a[1] <= b[0] for a, b in zip(loads, loads[1:])), loads
assert not subprocess.check_output(["llvm-nm", "--undefined-only", kernel])

for memory_mb, cpus in ((256, 1), (512, 1), (1024, 1), (512, 2), (512, 4)):
    cmd = [sys.argv[1] if len(sys.argv) > 1 else "qemu-system-loongarch64",
           "-machine", "virt", "-accel", "kvm", "-cpu", "host", "-m", f"{memory_mb}M",
           "-smp", str(cpus), "-nographic", "-monitor", "none", "-nic", "none",
           "-no-reboot", "-kernel", str(kernel)]
    try:
        result = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=5)
        output = result.stdout
        raise RuntimeError(f"Kernel exited unexpectedly: {result.returncode}: {output!r}")
    except subprocess.TimeoutExpired as error:
        output = error.stdout or b""
    (root / f"build/kernel-entry-{memory_mb}M-{cpus}cpu.log").write_bytes(output)
    for marker in [b"OpenBSD/loongarch64: entered linked kernel",
                   b"OpenBSD/loongarch64: permanent pmap installed, tables end ",
                   b"OpenBSD/loongarch64: entering MI main",
                   f"real mem  = {memory_mb * 1024 * 1024} ({memory_mb}MB)".encode(),
                   b"mainbus0 at root: QEMU virt", b"cpu0 at mainbus0:", b"TLB IPI ready",
                   f"CPU topology: {cpus} enabled, boot ID 0, 1 active".encode(),
                   b"com0: console",
                   b"root device: "]:
        assert marker in output, f"{memory_mb}M: missing milestone: {marker!r}: {output!r}"
    for cpu in range(1, cpus):
        assert f"CPU {cpu}: kernel entry, TLB IPI ready, scheduler parked".encode() in output, output
    assert b"panic:" not in output and b"Upper boundary" not in output, output
    print(f"PASS: {memory_mb}M, {cpus} described CPUs (one active), discovered RAM, UVM, cpu_startup, autoconfiguration, root prompt")
print("Kernel reaches root selection; storage, root mount, and userland remain untested.")
