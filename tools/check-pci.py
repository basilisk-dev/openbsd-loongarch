#!/usr/bin/env python3
"""Verify PCI/virtio disk attachment and completed backing-file reads."""
import json
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import time

root = Path(__file__).resolve().parent.parent
with tempfile.TemporaryDirectory(prefix="loong-pci-") as tmp:
    disk = Path(tmp) / "empty.raw"
    serial = Path(tmp) / "serial.log"
    with disk.open("wb") as stream:
        stream.truncate(16 * 1024 * 1024)
    cmd = [sys.argv[1] if len(sys.argv) > 1 else "qemu-system-loongarch64",
           "-machine", "virt", "-accel", "tcg", "-cpu", "la464", "-m", "512M",
           "-smp", "1", "-display", "none", "-serial", f"file:{serial}",
           "-monitor", "none", "-nic", "none", "-qmp", "stdio",
           "-no-reboot", "-kernel", str(root / "build/kernel/BRINGUP/bsd"),
           "-drive", f"file={disk},format=raw,if=none,id=disk",
           "-device", "virtio-blk-pci,drive=disk,addr=2,vectors=0",
           "-device", "virtio-net-pci,addr=3"]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, bufsize=0)
    def receive():
        line = bytearray()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if not select.select([proc.stdout], [], [], 0.1)[0]:
                continue
            char = proc.stdout.read(1)
            if not char:
                raise RuntimeError("QMP closed")
            line += char
            if char == b"\n":
                return json.loads(line)
        raise TimeoutError("QMP response timed out")
    def command(name):
        proc.stdin.write(json.dumps({"execute": name}).encode() + b"\n")
        while True:
            reply = receive()
            if "event" not in reply:
                assert "return" in reply, reply
                return reply["return"]
    try:
        assert "QMP" in receive()
        command("qmp_capabilities")
        deadline = time.monotonic() + 10
        while True:
            output = serial.read_bytes() if serial.exists() else b""
            if b"root device: " in output:
                break
            if proc.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError(f"Kernel did not reach root selection: {output!r}")
            time.sleep(0.05)
        pci = command("query-pci")
        (root / "build/pci-addresses.json").write_text(json.dumps(pci, indent=2) + "\n")
        devices = next(bus["devices"] for bus in pci if bus["bus"] == 0)
        allocated = []
        for slot in (2, 3):
            device = next(dev for dev in devices
                          if dev["slot"] == slot and dev["function"] == 0)
            modern = next(region for region in device["regions"]
                          if region["bar"] == 4)
            assert modern["type"] == "memory" and modern["mem_type_64"], modern
            assert modern["address"] > 0, modern
            for region in device["regions"]:
                if region["type"] != "memory" or region["address"] < 0:
                    continue  # Unmapped legacy BARs and ROMs are permitted.
                address, size = region["address"], region["size"]
                assert size > 0 and size & (size - 1) == 0, region
                assert address > 0 and address % size == 0, region
                assert address + size <= 1 << 32, region
                for start, end in allocated:
                    assert address + size <= start or address >= end, region
                allocated.append((address, address + size))
        stats = command("query-blockstats")
        (root / "build/pci-blockstats.json").write_text(json.dumps(stats, indent=2) + "\n")
        block = next(item for item in stats if item.get("device") == "disk")
        assert block["stats"]["rd_bytes"] > 0 and block["stats"]["rd_operations"] > 0, block
        assert block["stats"]["failed_rd_operations"] == 0, block
        assert block["stats"]["wr_bytes"] == 0, block
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.communicate(timeout=5)
        output = serial.read_bytes() if serial.exists() else b""
        (root / "build/pci-enumeration.log").write_bytes(output)
assert b"pcie0 at mainbus0: ECAM, buses 0-127" in output, output
for marker in [b"pci0 at pcie0 bus 0", b"virtio0 at pci0 dev 2 function 0",
               b"virtio0: PCH irq 18", b"vioblk0 at virtio0",
               b"sd0: 16MB, 512 bytes/sector, 32768 sectors",
               b"virtio1 at pci0 dev 3 function 0", b"root device: "]:
    assert marker in output, (marker, output)
assert b"panic:" not in output, output
print("PASS: PCI INTx mapping, virtio block attachment, sd0 geometry, completed disk reads")
print("PASS: 64-bit virtio BARs assigned below 4 GiB; mapped memory BARs aligned and disjoint")
print("No above-4-GiB BAR allocation, root filesystem, write/readback, sustained I/O, or network driver is tested.")
