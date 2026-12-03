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
parser.add_argument('--kernel-irqchip', choices=('on', 'off'), default='on',
                    help='KVM interrupt-controller location; CPU acceleration remains KVM')
mode = parser.add_mutually_exclusive_group()
mode.add_argument('--interrupts', action='store_true', help='exercise kernel exception/IPI dispatch')
mode.add_argument('--atomics', action='store_true', help='exercise concurrent upstream atomic and lock primitives')
mode.add_argument('--locks', action='store_true', help='exercise upstream mutex and recursive MP lock implementations')
mode.add_argument('--mapped-entry', action='store_true', help='exercise kernel secondary MMU and virtual-stack entry')
mode.add_argument('--fpu', action='store_true', help='exercise eager FPU ownership transfer between CPUs')
args = parser.parse_args()
qemu = args.qemu
prefix = 'smp-lock' if args.locks else ('smp-atomic' if args.atomics else ('smp-irq' if args.interrupts else 'smp-start'))
if args.fpu:
    prefix = 'smp-fpu'
if args.mapped_entry:
    prefix = 'smp-entry'
for cpus in (2, 4):
    events = []
    with tempfile.TemporaryDirectory(prefix='loong-'+prefix+'-') as tmp:
        endpoint = str(Path(tmp)/'qmp')
        debug_args = ['-gdb', f'unix:{tmp}/gdb,server=on,wait=off'] if args.mapped_entry else []
        proc = subprocess.Popen([qemu, '-machine', 'virt', '-accel', f'kvm,kernel-irqchip={args.kernel_irqchip}',
            '-cpu', 'host', '-m', '512M', '-smp', str(cpus), '-nographic',
            '-monitor', 'none', '-nic', 'none', '-no-reboot', '-S',
            '-qmp', f'unix:{endpoint},server=on,wait=off',
            '-kernel', str(root/'build'/f'{prefix}-{cpus}.elf')] + debug_args,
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
        except (TimeoutError, RuntimeError):
            if args.mapped_entry and proc.poll() is None:
                commands = [f'symbol-file -o 0xffff800000000000 {root}/build/{prefix}-{cpus}.elf',
                            f'target remote {tmp}/gdb', 'info threads',
                            'monitor info registers -a',
                            'maintenance packet Qqemu.PhyMemMode:1',
                            f'symbol-file {root}/build/{prefix}-{cpus}.elf',
                            'thread apply all x/8i ((unsigned long)$pc & 0x7fffffffffff)',
                            'p pmap_owner',
                            'p shootdown_lock', 'p ready', 'p requests', 'p replies',
                            'p expected_value', 'p expected_code',
                            'p wake_requests', 'p wake_replies',
                            'p shootdown_done', 'p locked_count']
                for cpu in range(cpus):
                    for field in ('ci_cpl', 'ci_idepth', 'ci_pmap_depth',
                                  'ci_tlb_request', 'ci_tlb_done'):
                        commands.append(f'p cpus[{cpu}].{field}')
                commands.append('detach')
                command = ['gdb', '-nx', '-batch']
                for item in commands:
                    command += ['-ex', item]
                try:
                    debug = subprocess.run(command, stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, timeout=15)
                    (root/'build'/f'{prefix}-{cpus}-stall.log').write_bytes(debug.stdout)
                except (OSError, subprocess.TimeoutExpired) as error:
                    (root/'build'/f'{prefix}-{cpus}-stall.log').write_text(str(error))
            raise
        finally:
            if proc.poll() is None:
                proc.kill()
            output = proc.communicate()[0]
            (root/'build'/f'{prefix}-{cpus}.log').write_bytes(output)
            (root/'build'/f'{prefix}-{cpus}-qmp.json').write_text(json.dumps(events, indent=2)+'\n')
        assert b'SMP_START_FAILED:' not in output, output
        marker = (b'SMP_IRQ_CPU_OK: 128 IPI request/reply rounds through exception dispatch\n'
            if args.interrupts else b'SMP_CPU_OK: mailbox entry and bidirectional IPI\n')
        if args.mapped_entry:
            assert output.count(b'SMP_SWITCH_LOCK_OK: remote root switch while pmap lock is held\n') == 1, output
            assert output.count(b'SMP_PMAP_SWITCH_OK: user roots, local TLB flush and remote activity\n') == 1, output
            assert output.count(b'SMP_EIO_ACK_OK: AP acknowledges CPU0 MSI banks, preserves other pending bits\n') == 1, output
            assert output.count(b'SMP_IOCSR_OK: full-word remote writes in both directions\n') == 1, output
            assert output.count(b'SMP_TIMER_OK: four local timer interrupts on every CPU\n') == 1, output
            assert output.count(b'SMP_IDLE_PENDING_OK: run queue, reschedule and software interrupt gates\n') == 1, output
            assert output.count(b'SMP_WAKE_OK: remote work and idle wakeups\n') == 1, output
            assert output.count(b'SMP_IFLUSH_OK: remote code replacement and acknowledgements\n') == 1, output
            assert output.count(b'SMP_PMAP_SYNC_OK: registered CPUs and broadcast invalidation\n') == 1, output
            marker = b'SMP_ENTRY_CPU_OK: mapped stack, cpu_info and IPI exceptions\n'
            assert output.count(b'SMP_PMAP_LOCK_OK: nested locking and shootdowns under contention\n') == 1, output
            assert output.count(b'SMP_SHOOTDOWN_OK: remote remapping and concurrent senders\n') == 1, output
        assert output.count(marker) == cpus - 1, output
        if args.interrupts:
            assert output.count(b'SMP_IPI_DRIVER_OK: per-CPU callbacks and reason bit 31\n') == 1, output
        if args.atomics:
            assert output.count(b'SMP_ATOMIC_OK: 20000 iterations per CPU, counters and lock invariants\n') == 1, output
        if args.fpu:
            assert output.count(b'SMP_FPU_OK: eager save and cross-CPU scalar/vector state transfer\n') == 1, output
        if args.locks:
            assert output.count(b'SMP_LOCK_TLB_OK: masked MI mutex wait services TLB requests\n') == 1, output
            assert output.count(b'SMP_INTC_TABLE_OK: callback snapshots and deferred slot reuse under contention\n') == 1, output
            assert output.count(b'SMP_MSI_RESERVE_OK: capacity, duplicates and concurrent slot reuse\n') == 1, output
            assert output.count(b'SMP_LOCK_OK: upstream mutex parking and recursive MP lock\n') == 1, output
        assert b'SMP_START_OK: hardware startup probe only\n' in output, output
        print(f'PASS: {prefix}, {cpus} CPUs, secondary startup, IPI exchange, guest poweroff')
print('This probe does not establish OpenBSD kernel SMP support.')
