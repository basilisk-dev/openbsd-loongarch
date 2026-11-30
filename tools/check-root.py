#!/usr/bin/env python3
"""Exercise FFS root mounting; this fixture deliberately has no init program."""
import os
from pathlib import Path
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time
root = Path(__file__).resolve().parent.parent
with tempfile.TemporaryDirectory(prefix="loong-root-") as tmp:
    disk = Path(tmp) / "root.img"
    shutil.copyfile(root / "build/root-test.img", disk)
    cmd = [sys.argv[1] if len(sys.argv) > 1 else "qemu-system-loongarch64",
           "-machine", "virt", "-accel", "tcg", "-cpu", "la464", "-m", "512M",
           "-smp", "1", "-nographic", "-monitor", "none", "-nic", "none",
           "-no-reboot", "-kernel", str(root / "build/kernel/BRINGUP/bsd"),
           "-drive", f"file={disk},format=raw,if=none,id=disk",
           "-device", "virtio-blk-pci,drive=disk,addr=2"]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, bufsize=0)
    output = b""
    prompts = [(rb"root device[^\r\n]*: $", b"sd0a\n"),
               (rb"swap device[^\r\n]*: $", b"\n")]
    stage = 0
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if not select.select([proc.stdout], [], [], 0.1)[0]:
                continue
            chunk = os.read(proc.stdout.fileno(), 65536)
            if not chunk:
                break
            output += chunk
            if stage < len(prompts) and re.search(prompts[stage][0], output):
                proc.stdin.write(prompts[stage][1])
                stage += 1
            if b"panic:" in output:
                # Allow the complete diagnostic line to arrive.
                if b"\n" in output.split(b"panic:", 1)[1]:
                    break
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.communicate(timeout=5)
        (root / "build/root-mount.log").write_bytes(output)
print(output.decode(errors="replace"), end="")
assert b"panic: no init" in output, "FFS root/init lookup milestone not reached"
assert b"com0: console" in output, "MI serial console handoff did not complete"
assert b"com0 at mainbus0: ns16550a, 16 byte fifo" in output, output
assert b"root on sd0a" in output and b"init: not found" in output, output
assert output.count(b"panic:") == 1, output
print("FFS root reached init lookup; this fixture has no userland and is not a completed boot.")
