#!/usr/bin/env python3
"""Validate secondary mailbox startup and IPI exchange, not kernel SMP."""
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

root = Path(__file__).resolve().parent.parent
qemu = sys.argv[1] if len(sys.argv) > 1 else 'qemu-system-loongarch64'
for cpus in (2, 4):
    events = []
    with tempfile.TemporaryDirectory(prefix='loong-smp-start-') as tmp:
        endpoint = str(Path(tmp)/'qmp')
        proc = subprocess.Popen([qemu, '-machine', 'virt', '-accel', 'tcg',
            '-cpu', 'la464', '-m', '512M', '-smp', str(cpus), '-nographic',
            '-monitor', 'none', '-nic', 'none', '-no-reboot', '-S',
            '-qmp', f'unix:{endpoint},server=on,wait=off',
            '-kernel', str(root/'build'/f'smp-start-{cpus}.elf')],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        try:
            with socket.socket(socket.AF_UNIX) as sock:
                deadline = time.monotonic() + 10
                while True:
                    try:
                        sock.connect(endpoint)
                        break
                    except (FileNotFoundError, ConnectionRefusedError):
                        if proc.poll() is not None or time.monotonic() >= deadline:
                            raise RuntimeError('QMP did not start')
                        time.sleep(0.02)
                sock.settimeout(20)
                with sock.makefile('rb') as stream:
                    assert 'QMP' in json.loads(stream.readline())
                    sock.sendall(b'{"execute":"qmp_capabilities"}\n')
                    assert 'return' in json.loads(stream.readline())
                    sock.sendall(b'{"execute":"cont"}\n')
                    while True:
                        line = stream.readline()
                        if not line:
                            raise RuntimeError('QMP closed before guest shutdown')
                        event = json.loads(line)
                        events.append(event)
                        if event.get('event') == 'SHUTDOWN':
                            assert event['data']['guest'] is True, event
                            assert event['data']['reason'] == 'guest-shutdown', event
                            break
            assert proc.wait(timeout=5) == 0
        finally:
            if proc.poll() is None:
                proc.kill()
            output = proc.communicate()[0]
            (root/'build'/f'smp-start-{cpus}.log').write_bytes(output)
            (root/'build'/f'smp-start-{cpus}-qmp.json').write_text(json.dumps(events, indent=2)+'\n')
        assert b'SMP_START_FAILED:' not in output, output
        assert output.count(b'SMP_CPU_OK: mailbox entry and bidirectional IPI\n') == cpus - 1, output
        assert b'SMP_START_OK: hardware startup probe only\n' in output, output
        print(f'PASS: {cpus} CPUs, secondary startup, IPI exchange, guest poweroff')
print('This probe does not establish OpenBSD kernel SMP support.')
