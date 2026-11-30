#!/usr/bin/env python3
"""Bounded serial smoke test; deliberately tests only the bootstrap probe."""
from pathlib import Path
import subprocess
import struct
import sys

root = Path(__file__).resolve().parent.parent
for name, kind, osabi in [("probe.o", 1, 12), ("boot-probe.elf", 2, 0)]:
    header = (root / "build" / name).read_bytes()[:64]
    if (header[:7] != b"\x7fELF\x02\x01\x01" or header[7] != osabi
            or struct.unpack_from("<HH", header, 16) != (kind, 258)):
        raise SystemExit(f"Unexpected ELF format or ABI: {name}")
command = [sys.argv[1] if len(sys.argv) > 1 else "qemu-system-loongarch64",
           "-machine", "virt", "-accel", "tcg", "-cpu", "la464", "-m", "512M",
           "-smp", "1", "-nographic", "-monitor", "none", "-nic", "none",
           "-no-reboot", "-kernel", str(root / "build/boot-probe.elf")]
try:
    result = subprocess.run(command, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=10)
    output = result.stdout
except subprocess.TimeoutExpired as error:
    output = error.stdout or b""
(root / "build/boot-probe.log").write_bytes(output)
print(output.decode(errors="replace"), end="")
expected = [b"PASS: OpenBSD early console transmit and loopback receive",
            b"PASS: ELF entry, stack, C, BSS, RAM, polling UART",
            b"PASS: synchronous exception and ertn",
            b"PASS: timer interrupt and return",
            b"PASS: OpenBSD libkern and machine types",
            b"PASS: kernel setjmp/longjmp saved registers and stack",
            b"PASS: full integer trap frame and nested exceptions",
            b"PASS: PLV3 traps, kernel stack switch, privilege rejection, return",
            b"PASS: OpenBSD word, doubleword, pointer atomics and barriers",
            b"PASS: process registers, PC validation, privileged state preservation",
            b"PASS: copy routines, bounds, strings, hardware fault recovery",
            b"PASS: four-level TLB refill, ASIDs, invalidation, R/W/X permissions, UVM page copy/zero, pmap bootstrap/lookup/mutations/growth, PLV3 address-space switch and code synchronization, scalar/LSX/LASX contexts, process stack switch, fork/exec/signal context, syscall results, IPL/soft interrupts, CPU IRQ dispatch and idle wakeup, PCH/EIO UART interrupts, timer deadlines, table reclamation, pmap reference/modify faults and protection, bus space and UART MMIO, DMA bounce synchronization, Internet checksums"]
if any(marker not in output for marker in expected) or b"FAIL:" in output:
    raise SystemExit("Bootstrap smoke test failed; see build/boot-probe.log")
print("Bootstrap smoke test passed (not an OS boot test).")
