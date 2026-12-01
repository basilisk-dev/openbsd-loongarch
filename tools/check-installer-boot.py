#!/usr/bin/env python3
"""Boot the actual installer, enter its shell, and check its embedded root."""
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
parser.add_argument('qemu', nargs='?', default='qemu-system-loongarch64')
parser.add_argument('--kernel', type=Path, default=root / 'build/bsd.installer.native')
parser.add_argument('--efi-media', type=Path)
parser.add_argument('--log-prefix', default='installer-boot')
args = parser.parse_args()
if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', args.log_prefix):
    parser.error('--log-prefix must be a filename prefix')
log = root / 'build' / f'{args.log_prefix}-test.log'
with tempfile.TemporaryDirectory(prefix='installer-boot-') as temp:
    command = [args.qemu, '-machine', 'virt', '-accel', 'tcg', '-cpu', 'la464',
               '-m', '1024M', '-smp', '1', '-nographic', '-monitor', 'none',
               '-nic', 'none', '-no-reboot']
    if args.efi_media:
        variables = Path(temp) / 'vars.fd'
        shutil.copyfile('/usr/share/qemu/edk2-loongarch64-vars.fd', variables)
        command += ['-drive', 'if=pflash,format=raw,readonly=on,file=/usr/share/qemu/edk2-loongarch64-code.fd',
                    '-drive', f'if=pflash,format=raw,file={variables}',
                    '-drive', f'if=none,id=efi,format=raw,readonly=on,file={args.efi_media.resolve()}',
                    '-device', 'virtio-blk-pci,drive=efi,addr=0x1f,bootindex=1',
                    '-object', 'rng-random,id=efirng,filename=/dev/urandom',
                    '-device', 'virtio-rng-pci,rng=efirng,addr=0x1e']
    else:
        command += ['-kernel', str(args.kernel.resolve()), '-append', '-s']
    proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT)
    output = bytearray()
    shell_answered = menu_answered = checked = False
    try:
        with log.open('wb', buffering=0) as stream:
            deadline = time.monotonic() + 150
            while time.monotonic() < deadline:
                if not select.select([proc.stdout], [], [], 0.2)[0]:
                    if proc.poll() is not None:
                        break
                    continue
                data = os.read(proc.stdout.fileno(), 65536)
                if not data:
                    break
                output.extend(data)
                stream.write(data)
                if b'panic:' in output:
                    raise RuntimeError('installer kernel panic')
                if not shell_answered and b'Enter pathname of shell or RETURN for sh:' in output:
                    proc.stdin.write(b'\n'); proc.stdin.flush()
                    shell_answered = True
                if not menu_answered and b'(I)nstall, (U)pgrade, (A)utoinstall or (S)hell?' in output:
                    proc.stdin.write(b's\n'); proc.stdin.flush()
                    menu_answered = True
                if menu_answered and not checked and re.search(rb'(?:^|[\r\n])# $', output):
                    proc.stdin.write(b"set -e; test \"$(arch -s)\" = loongarch64; test \"$(sysctl -n kern.osrelease)\" = 8.0; test -c /dev/console; test -b /dev/rd0a; test -s /install.sub; print -r -- 'installer root write' > /tmp/boot-check; test \"$(cat /tmp/boot-check)\" = 'installer root write'; print -r -- INSTALLER_SHELL_OK; halt -p\n")
                    proc.stdin.flush()
                    checked = True
            assert proc.wait(timeout=5) == 0, 'QEMU did not exit cleanly'
        for marker in (b'root on rd0a', b'Welcome to the OpenBSD/loongarch64 8.0 installation program.',
                       b'\nINSTALLER_SHELL_OK\r\n', b'syncing disks... done',
                       b'Attempting to power down...'):
            assert marker in output, f'missing {marker!r}'
        assert menu_answered and checked
        if args.efi_media:
            assert b'EFI_FFS_KERNEL:' in output
            assert b'EFI_RANDOM_OK:' in output and b'random: good seed from bootblocks' in output
            assert b'warning: no entropy supplied' not in output
        print(f'INSTALLER_BOOT_OK: menu, LoongArch shell, embedded-root writes and clean shutdown; {log}')
    except Exception as error:
        raise SystemExit(f'{error}; inspect {log}') from error
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
