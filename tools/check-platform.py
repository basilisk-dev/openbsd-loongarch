#!/usr/bin/env python3
"""Require guest-originated QEMU reset/poweroff events, not merely VM exit."""
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

root = Path(__file__).resolve().parent.parent
qemu = sys.argv[1] if len(sys.argv) > 1 else "qemu-system-loongarch64"
for mode, reason in [("reset", "guest-reset"), ("powerdown", "guest-shutdown")]:
    events = []
    with tempfile.TemporaryDirectory(prefix="loong-platform-") as tmp:
        endpoint = str(Path(tmp) / "qmp")
        cmd = [qemu, "-machine", "virt", "-accel", "tcg", "-cpu", "la464",
               "-m", "512M", "-smp", "1", "-display", "none", "-serial", "none",
               "-monitor", "none", "-nic", "none", "-no-reboot", "-S",
               "-qmp", f"unix:{endpoint},server=on,wait=off", "-kernel",
               str(root / f"build/platform-{mode}.elf")]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            deadline = time.monotonic() + 10
            with socket.socket(socket.AF_UNIX) as sock:
                while True:
                    try:
                        sock.connect(endpoint)
                        break
                    except (FileNotFoundError, ConnectionRefusedError):
                        if proc.poll() is not None or time.monotonic() > deadline:
                            raise RuntimeError("QMP did not start")
                        time.sleep(0.02)
                sock.settimeout(5)
                stream = sock.makefile("rb")
                greeting = json.loads(stream.readline())
                assert "QMP" in greeting, greeting
                sock.sendall(b'{"execute":"qmp_capabilities"}\n')
                reply = json.loads(stream.readline())
                assert "return" in reply, reply
                sock.sendall(b'{"execute":"cont"}\n')
                while True:
                    line = stream.readline()
                    if not line:
                        break
                    event = json.loads(line)
                    events.append(event)
                    if event.get("event") == "SHUTDOWN":
                        assert event["data"]["guest"] is True, event
                        assert event["data"]["reason"] == reason, event
                        break
                assert any(e.get("event") == "SHUTDOWN" for e in events), events
            assert proc.wait(timeout=5) == 0, proc.returncode
        finally:
            if proc.poll() is None:
                proc.kill()
            stdout, stderr = proc.communicate()
            (root / f"build/platform-{mode}.log").write_text(
                json.dumps(events, indent=2) + "\n" + stderr.decode(errors="replace"))
    print(f"PASS: QEMU virt {mode}: {reason}")
print("Platform register tests passed; check-user separately tests synced kernel shutdown.")
