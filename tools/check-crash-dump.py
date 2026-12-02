#!/usr/bin/env python3
"""Write and recover a real crash dump on a disposable installed KVM disk.

The disk is modified in place. Use a copy of the installed development fixture
with a dump-capable kernel and symbol-aware EFI loader. The 192 MiB guest fits
its RAM dump in the install fixture's 256 MiB swap partition.
"""
import argparse
import os
from pathlib import Path
import re
import select
import shutil
import subprocess
import tempfile
import time

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--disk', type=Path, required=True)
parser.add_argument('--log-prefix', default='crash-dump')
args = parser.parse_args()
if not args.disk.is_file():
    parser.error('disposable installed disk does not exist')
if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', args.log_prefix):
    parser.error('invalid log prefix')

scripts = {
    'write': r'''set -e
uname -a
swapctl -l
test ! -e /var/dump-test/bsd.symbols
mkdir -p /var/dump-test
test -d /var/crash
test ! -e /var/crash/bsd.0.core
# Normal early-boot savecore runs before securelevel restricts /dev/mem.
printf '%s\n' 'savecore_flags="-v -N /var/dump-test/bsd.symbols"' >> /etc/rc.conf.local
# Preserve the running kernel's exact symbols despite background kernel relinking.
dd if=/dev/ksyms of=/var/dump-test/bsd.symbols bs=64k
sync
printf 'DUMP_WRITE_READY\n'
halt -dp
''',
    'recover': r'''set -e
test -s /var/crash/bsd.0
test -s /var/crash/bsd.0.core
dmesg -N /var/crash/bsd.0 -M /var/crash/bsd.0.core > /var/dump-test/dmesg
grep 'OpenBSD' /var/dump-test/dmesg
grep 'root on sd0a' /var/dump-test/dmesg
printf 'DUMP_RECOVERY_OK\n'
''',
}
for phase, script in scripts.items():
    with tempfile.TemporaryDirectory(prefix='crash-dump-') as temp:
        variables = Path(temp)/'vars.fd'
        shutil.copyfile('/usr/share/qemu/edk2-loongarch64-vars.fd', variables)
        command = ['qemu-system-loongarch64', '-machine', 'virt', '-accel', 'kvm',
                   '-cpu', 'host', '-m', '192M', '-smp', '1', '-nographic',
                   '-monitor', 'none', '-no-reboot',
                   '-drive', 'if=pflash,format=raw,readonly=on,file=/usr/share/qemu/edk2-loongarch64-code.fd',
                   '-drive', f'if=pflash,format=raw,file={variables}',
                   '-drive', f'if=none,id=root,format=raw,file={args.disk.resolve()}',
                   '-device', 'virtio-blk-pci,drive=root,addr=2,bootindex=1',
                   '-netdev', 'user,id=net0', '-device', 'virtio-net-pci,netdev=net0,addr=3',
                   '-object', 'rng-random,id=rng,filename=/dev/urandom',
                   '-device', 'virtio-rng-pci,rng=rng,addr=0x1e']
        proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT)
        output = bytearray()
        stage = 0
        try:
            with (root/'build'/f'{args.log_prefix}-{phase}.log').open('wb', buffering=0) as log:
                deadline = time.monotonic() + 900
                while time.monotonic() < deadline:
                    if not select.select([proc.stdout], [], [], 0.2)[0]:
                        if proc.poll() is not None:
                            break
                        continue
                    data = os.read(proc.stdout.fileno(), 65536)
                    if not data:
                        break
                    output.extend(data)
                    log.write(data)
                    if b'panic:' in output or b'Enter pathname of shell' in output:
                        raise RuntimeError('unexpected panic or single-user boot')
                    answer = None
                    if stage == 0 and re.search(rb'login: $', output):
                        answer = b'root\n'; stage = 1
                    elif stage == 1 and re.search(rb'Password: *$', output):
                        answer = b'LoongArch-Test-Only\n'; stage = 2
                    elif stage == 2 and re.search(rb'# $', output):
                        answer = ("cat > /tmp/dump-check.sh <<'DUMP_SCRIPT_END'\n" + script +
                                  "DUMP_SCRIPT_END\n/bin/sh /tmp/dump-check.sh || echo DUMP_CHECK_FAILED\n" +
                                  "halt -p\n").encode()
                        stage = 3
                    if answer is not None:
                        proc.stdin.write(answer); proc.stdin.flush()
                if proc.wait(timeout=5) != 0:
                    raise RuntimeError('QEMU did not exit cleanly')
            required = [b'EFI_SYMBOLS_OK:', b'Attempting to power down...', b'syncing disks... done']
            required += ([b'\nDUMP_WRITE_READY\r\n', b'crash dump complete'] if phase == 'write'
                         else [b'\nDUMP_RECOVERY_OK\r\n'])
            if b'\nDUMP_CHECK_FAILED\r\n' in output or any(m not in output for m in required):
                raise RuntimeError(f'{phase}: dump verification failed; inspect log')
            print('CRASH_DUMP_PHASE_OK:', phase, flush=True)
        finally:
            if proc.poll() is None:
                proc.kill(); proc.wait()
print('CRASH_DUMP_OK: real RAM dump recovered with savecore and read with libkvm/dmesg')
