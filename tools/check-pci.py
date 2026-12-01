#!/usr/bin/env python3
"""Verify PCI/virtio disk attachment and completed backing-file reads."""
import argparse
import json
from pathlib import Path
import select
import socket
import subprocess
import tempfile
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("qemu", nargs="?", default="qemu-system-loongarch64")
parser.add_argument("--kernel", type=Path, help="override the kernel image")
mode = parser.add_mutually_exclusive_group()
mode.add_argument("--high-bars", action="store_true",
                    help="seed firmware-like BARs in QEMU la464 high MMIO")
mode.add_argument("--allocate-high", action="store_true",
                  help="require new modern BAR assignments in high MMIO")
mode.add_argument("--bridge", action="store_true",
                  help="attach the disk behind a PCIe root port")
mode.add_argument("--nested-bridge", action="store_true",
                  help="put a PCIe-to-PCI bridge below the root port")
args = parser.parse_args()
args.bridge = args.bridge or args.nested_bridge
high = args.high_bars or args.allocate_high
prefix = "pci-nested" if args.nested_bridge else "pci-bridge" if args.bridge else "pci-high-alloc" if args.allocate_high else "pci-high" if high else "pci"
root = Path(__file__).resolve().parent.parent
with tempfile.TemporaryDirectory(prefix="loong-pci-") as tmp:
    disk = Path(tmp) / "empty.raw"
    serial = Path(tmp) / "serial.log"
    with disk.open("wb") as stream:
        stream.truncate(16 * 1024 * 1024)
    cmd = [args.qemu,
           "-machine", "virt,highmem-mmio=on" if high else "virt",
           "-accel", "tcg", "-cpu", "la464", "-m", "512M",
           "-smp", "1", "-display", "none", "-serial", f"file:{serial}",
           "-monitor", "none", "-nic", "none", "-qmp", "stdio",
           "-no-reboot", "-kernel", str(args.kernel or root / "build/kernel/BRINGUP/bsd"),
           "-drive", f"file={disk},format=raw,if=none,id=disk"]
    if args.bridge:
        cmd += ["-device", "pcie-root-port,id=bridge,addr=1,chassis=1"]
        if args.nested_bridge:
            cmd += ["-device", "pcie-pci-bridge,id=inner,bus=bridge,addr=0"]
        bus = "inner" if args.nested_bridge else "bridge"
        slot = 1 if args.nested_bridge else 0
        cmd += ["-device", f"virtio-blk-pci,drive=disk,bus={bus},addr={slot},vectors=0"]
    else:
        cmd += ["-device", "virtio-blk-pci,drive=disk,addr=2,vectors=0"]
    cmd += ["-device", "virtio-net-pci,addr=3"]
    if args.high_bars:
        cmd += ["-S", "-qtest", f"unix:{tmp}/qtest,server=on,wait=off",
                "-qtest-log", "/dev/null"]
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
        if args.high_bars:
            # QEMU 11 la464 advertises this window in its generated FDT.
            # Program ECAM before CPU execution to simulate firmware BARs.
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as qt:
                qt.settimeout(5)
                qt.connect(f"{tmp}/qtest")
                with qt.makefile("rwb", buffering=0) as stream:
                    for slot in (2, 3):
                        config = 0x20000000 + (slot << 15)
                        address = 0x700000000000 + (slot - 2) * 0x4000
                        for offset, value in ((0x20, (address & 0xffffffff) | 0xc),
                                              (0x24, address >> 32), (0x04, 6)):
                            request = f"writel {config + offset:#x} {value:#x}\n"
                            stream.write(request.encode())
                            assert stream.readline() == b"OK\n"
            command("cont")
        deadline = time.monotonic() + 10
        while True:
            output = serial.read_bytes() if serial.exists() else b""
            if b"root device: " in output:
                break
            if proc.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError(f"Kernel did not reach root selection: {output!r}")
            time.sleep(0.05)
        pci = command("query-pci")
        (root / f"build/{prefix}-addresses.json").write_text(json.dumps(pci, indent=2) + "\n")
        devices = next(bus["devices"] for bus in pci if bus["bus"] == 0)
        allocated = []
        endpoints = []
        if args.bridge:
            bridge = next(dev for dev in devices if dev["slot"] == 1)
            bridges = [bridge]
            if args.nested_bridge:
                bridges.append(bridge["pci_bridge"]["devices"][0])
            endpoints.append(bridges[-1]["pci_bridge"]["devices"][0])
            expected_bus = 2 if args.nested_bridge else 1
            assert endpoints[0]["bus"] == expected_bus and endpoints[0]["slot"] == (1 if args.nested_bridge else 0), bridges
        else:
            endpoints.append(next(dev for dev in devices if dev["slot"] == 2))
        endpoints.append(next(dev for dev in devices if dev["slot"] == 3))
        for slot, device in zip((2, 3), endpoints):
            modern = next(region for region in device["regions"]
                          if region["bar"] == 4)
            assert modern["type"] == "memory" and modern["mem_type_64"], modern
            assert modern["address"] > 0, modern
            if high:
                expected = 0x700000000000 + (slot - 2) * 0x4000
                assert modern["address"] == expected, modern
            for region in device["regions"]:
                if region["type"] != "memory" or region["address"] < 0:
                    continue  # Unmapped legacy BARs and ROMs are permitted.
                address, size = region["address"], region["size"]
                assert size > 0 and size & (size - 1) == 0, region
                assert address > 0 and address % size == 0, region
                if args.bridge and device is endpoints[0]:
                    for parent in bridges:
                        window = parent["pci_bridge"]["bus"]["memory_range"]
                        assert window["base"] <= address, (window, region)
                        assert address + size - 1 <= window["limit"], (window, region)
                if not high or not region.get("mem_type_64"):
                    assert address + size <= 1 << 32, region
                for start, end in allocated:
                    assert address + size <= start or address >= end, region
                allocated.append((address, address + size))
        stats = command("query-blockstats")
        (root / f"build/{prefix}-blockstats.json").write_text(json.dumps(stats, indent=2) + "\n")
        block = next(item for item in stats if item.get("device") == "disk")
        assert block["stats"]["rd_bytes"] > 0 and block["stats"]["rd_operations"] > 0, block
        assert block["stats"]["failed_rd_operations"] == 0, block
        assert block["stats"]["wr_bytes"] == 0, block
    finally:
        if proc.poll() is None:
            proc.terminate()
        _, errors = proc.communicate(timeout=5)
        (root / f"build/{prefix}-qemu.log").write_bytes(errors)
        output = serial.read_bytes() if serial.exists() else b""
        (root / f"build/{prefix}-enumeration.log").write_bytes(output)
assert b"pcie0 at mainbus0: ECAM, buses 0-127" in output, output
disk_attach = (b"virtio0 at pci2 dev 1 function 0" if args.nested_bridge else
               b"virtio0 at pci1 dev 0 function 0" if args.bridge else
               b"virtio0 at pci0 dev 2 function 0")
disk_irq = (b"virtio0: PCH irq 17" if args.bridge and not args.nested_bridge
            else b"virtio0: PCH irq 18")
if args.bridge:
    assert b"ppb0 at pci0 dev 1 function 0" in output, output
    assert b"pci1 at ppb0 bus 1" in output, output
if args.nested_bridge:
    assert b"ppb1 at pci1 dev 0 function 0" in output, output
    assert b"pci2 at ppb1 bus 2" in output, output
for marker in [b"pci0 at pcie0 bus 0", disk_attach,
               disk_irq, b"vioblk0 at virtio0",
               b"sd0: 16MB, 512 bytes/sector, 32768 sectors",
               b"virtio1 at pci0 dev 3 function 0", b"root device: "]:
    assert marker in output, (marker, output)
assert b"panic:" not in output, output
print("PASS: PCI INTx mapping, virtio block attachment, sd0 geometry, completed disk reads")
print("PASS: 64-bit virtio BARs " +
      ("assigned above 4 GiB" if args.allocate_high else
       "preserved above 4 GiB" if args.high_bars else "assigned below 4 GiB") +
      "; mapped memory BARs aligned and disjoint")
print("No root filesystem, write/readback, sustained I/O, or network driver is tested.")
