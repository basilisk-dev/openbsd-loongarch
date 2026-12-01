#!/usr/bin/env python3
"""Validate secondary mailbox startup and IPI exchange, not kernel SMP."""
import argparse
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import time

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('qemu', nargs='?', default='qemu-system-loongarch64')
parser.add_argument('--interrupts', action='store_true', help='exercise kernel exception/IPI dispatch')
args = parser.parse_args()
qemu = args.qemu
prefix = 'smp-irq' if args.interrupts else 'smp-start'
for cpus in (2, 4):
    events = []
    with tempfile.TemporaryDirectory(prefix='loong-'+prefix+'-') as tmp:
        endpoint = str(Path(tmp)/'qmp')
        proc = subprocess.Popen([qemu, '-machine', 'virt', '-accel', 'tcg',
            '-cpu', 'la464', '-m', '512M', '-smp', str(cpus), '-nographic',
            '-monitor', 'none', '-nic', 'none', '-no-reboot', '-S',
            '-qmp', f'unix:{endpoint},server=on,wait=off',
            '-kernel', str(root/'build'/f'{prefix}-{cpus}.elf')],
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
            (root/'build'/f'{prefix}-{cpus}.log').write_bytes(output)
            (root/'build'/f'{prefix}-{cpus}-qmp.json').write_text(json.dumps(events, indent=2)+'\n')
        assert b'SMP_START_FAILED:' not in output, output
        marker = (b'SMP_IRQ_CPU_OK: 128 IPI request/reply rounds through exception dispatch\n'
            if args.interrupts else b'SMP_CPU_OK: mailbox entry and bidirectional IPI\n')
        assert output.count(marker) == cpus - 1, output
        assert b'SMP_START_OK: hardware startup probe only\n' in output, output
        print(f'PASS: {prefix}, {cpus} CPUs, secondary startup, IPI exchange, guest poweroff')
print('This probe does not establish OpenBSD kernel SMP support.')
