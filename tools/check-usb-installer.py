#!/usr/bin/env python3
"""Boot a read-only all-sets USB image under KVM and verify its contents in OpenBSD."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import select
import shutil
import socket
import subprocess
import tempfile
import time

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--media', type=Path, required=True)
parser.add_argument('--log-prefix', default='usb-installer')
parser.add_argument('--require-acpi', action='store_true')
parser.add_argument('--diagnostic-kernel', type=Path, help='verify an intentionally different boot-test kernel; does not qualify matching release media')
parser.add_argument('--require-console-diagnostic', action='store_true', help='wait for automatic timer progress before providing console input')
parser.add_argument('--usb-controller', choices=('xhci','ehci','ohci'), default='xhci')
parser.add_argument('--controller-smoke', action='store_true', help='check boot files and USB reads without hashing the full release')
parser.add_argument('--firmware-virtio', action='store_true', help='boot firmware via a separate read-only virtio copy; still verify files through USB')
parser.add_argument('--require-irq-diagnostic', action='store_true', help='wait for three EHCI/interrupt snapshots before console input')
parser.add_argument('--require-irq-probe', action='store_true', help='require exactly one delivered virtual MSI self-test interrupt')
parser.add_argument('--require-usb-keyboard', action='store_true', help='inject a USB key and verify key-down/up events through wskbd')
args = parser.parse_args()
if args.require_irq_probe and not args.require_irq_diagnostic:
    parser.error('--require-irq-probe requires --require-irq-diagnostic')
if args.require_irq_diagnostic and args.usb_controller != 'ehci':
    parser.error('--require-irq-diagnostic requires --usb-controller ehci')
if args.require_usb_keyboard and args.usb_controller == 'ehci':
    parser.error('USB keyboard requires xhci or ohci; this EHCI fixture has no USB 1 companion')
if not args.media.is_file() or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*',args.log_prefix):
    parser.error('provide an image file and a simple log prefix')
logpath = root/'build'/f'{args.log_prefix}-test.log'
with tempfile.TemporaryDirectory(prefix='usb-installer-') as tmp:
    variables = Path(tmp)/'vars.fd'
    shutil.copyfile('/usr/share/qemu/edk2-loongarch64-vars.fd',variables)
    controller = {'xhci':'qemu-xhci','ehci':'usb-ehci','ohci':'pci-ohci'}[args.usb_controller]
    cmd = ['qemu-system-loongarch64','-machine','virt','-accel','kvm,kernel-irqchip=off',
           '-cpu','host','-m','2048M','-smp','1','-nographic','-monitor','none',
           '-no-reboot','-nic','none',
           '-drive','if=pflash,format=raw,readonly=on,file=/usr/share/qemu/edk2-loongarch64-code.fd',
           '-drive',f'if=pflash,format=raw,file={variables}',
           '-device',controller+',id=xhci',
           '-drive',f'if=none,id=usb,format=raw,readonly=on,file={args.media.resolve()}',
           '-device','usb-storage,bus=xhci.0,drive=usb,bootindex=1',
           '-object','rng-random,id=rng,filename=/dev/urandom',
           '-device','virtio-rng-pci,rng=rng']
    if args.firmware_virtio:
        cmd += ['-drive',f'if=none,id=efiboot,format=raw,readonly=on,file={args.media.resolve()}',
                '-device','virtio-blk-pci,drive=efiboot,bootindex=0']
    if args.require_usb_keyboard:
        cmd += ['-device', 'usb-kbd,bus=xhci.0',
                '-qmp', f'unix:{tmp}/qmp,server=on,wait=off']
    proc = subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    output = bytearray()
    menu = started = False
    keyboard_sent = False
    qmp_sock = qmp_stream = None
    try:
        if args.require_usb_keyboard:
            qmp_sock = socket.socket(socket.AF_UNIX)
            deadline = time.monotonic() + 10
            while True:
                try:
                    qmp_sock.connect(f'{tmp}/qmp')
                    break
                except (FileNotFoundError, ConnectionRefusedError):
                    if proc.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError('QMP did not start')
                    time.sleep(0.05)
            qmp_sock.settimeout(5)
            qmp_stream = qmp_sock.makefile('rb')
            assert 'QMP' in json.loads(qmp_stream.readline())

            def qmp(command, arguments=None):
                qmp_sock.sendall((json.dumps({'execute': command, 'arguments': arguments or {}}) + '\n').encode())
                while True:
                    reply = json.loads(qmp_stream.readline())
                    if 'event' in reply:
                        continue
                    assert 'return' in reply, reply
                    return reply['return']

            qmp('qmp_capabilities')
        with logpath.open('wb',buffering=0) as log:
            deadline = time.monotonic()+600
            while time.monotonic() < deadline:
                if not select.select([proc.stdout],[],[],1)[0]:
                    if proc.poll() is not None:
                        break
                    continue
                data = os.read(proc.stdout.fileno(),65536)
                if not data:
                    break
                output.extend(data)
                log.write(data)
                if started and output.count(b'(I)nstall, (U)pgrade, (A)utoinstall or (S)hell?') > 1:
                    raise RuntimeError('verification shell exited early; see '+str(logpath))
                if b'panic:' in output or b'splassert:' in output:
                    raise RuntimeError('kernel failure; see '+str(logpath))
                if args.require_usb_keyboard and not keyboard_sent and b'\nUSB_KEYBOARD_READY\r\n' in output:
                    qmp('send-key', {'keys': [{'type': 'qcode', 'data': 'a'}], 'hold-time': 100})
                    keyboard_sent = True
                if not menu and b'(I)nstall, (U)pgrade, (A)utoinstall or (S)hell?' in output and (not args.require_console_diagnostic or b'PHYSICAL_DIAG_ALIVE: 3' in output) and (not args.require_irq_diagnostic or (b'IRQ_DIAG round=3' in output and b'USB_DIAG round=3' in output)):
                    proc.stdin.write(b's\n');proc.stdin.flush();menu = True
                if menu and not started and re.search(rb'(?:^|[\r\n])# $',output):
                    commands = b'''set -e
(cd /dev && sh MAKEDEV sd0)
test "$(arch -s)" = loongarch64
mkdir -p /mnt
mount -t msdos -o ro,-l /dev/sd0i /mnt
cd /mnt/8.0/loongarch64
for f in bsd bsd.rd BOOTLOONGARCH64.EFI miniroot80.img base80.tgz comp80.tgz game80.tgz man80.tgz xbase80.tgz xfont80.tgz xserv80.tgz xshare80.tgz; do test -s "$f"; done
while read -r algorithm name equal expected; do
    test "$algorithm" = SHA256
    test "$equal" = =
    name=${name#?}; name=${name%?}
    test "$(sha256 -q "$name")" = "$expected"
done < SHA256
test "$(sha256 -q bsd.rd)" = "$(sha256 -q /mnt/bsd.elf)"
test "$(sha256 -q BOOTLOONGARCH64.EFI)" = "$(sha256 -q /mnt/efi/boot/bootloongarch64.efi)"
print -r -- USB_INSTALLER_SETS_OK
cd /
umount /mnt
halt -p
'''
                    if args.firmware_virtio:
                        commands = commands.replace(b'MAKEDEV sd0', b'MAKEDEV sd1').replace(b'/dev/sd0i', b'/dev/sd1i')
                    if args.controller_smoke:
                        start = commands.index(b'while read -r algorithm')
                        end = commands.index(b'done < SHA256') + len(b'done < SHA256')
                        commands = commands[:start] + commands[end:]
                    if args.diagnostic_kernel:
                        digest = hashlib.sha256(args.diagnostic_kernel.read_bytes()).hexdigest()
                        commands = commands.replace(
                            b'test "$(sha256 -q bsd.rd)" = "$(sha256 -q /mnt/bsd.elf)"',
                            ('test "$(sha256 -q /mnt/bsd.elf)" = "'+digest+'"').encode())
                    if args.require_usb_keyboard:
                        # LoongArch64 wscons_event: two 32-bit fields and timeval.
                        # Compare type/USB usage, excluding the variable timestamp.
                        down = hashlib.sha256(bytes.fromhex('0200000004000000')).hexdigest()
                        up = hashlib.sha256(bytes.fromhex('0100000004000000')).hexdigest()
                        keyboard = f'''(cd /dev && sh MAKEDEV wskbd0)
exec 3</dev/wskbd0
print -r -- USB_KEYBOARD_READY
dd bs=24 count=2 <&3 > /tmp/keyevents
exec 3<&-
test "$(dd if=/tmp/keyevents bs=1 count=8 2>/dev/null | sha256 -q)" = "{down}"
test "$(dd if=/tmp/keyevents bs=1 skip=24 count=8 2>/dev/null | sha256 -q)" = "{up}"
print -r -- USB_KEYBOARD_OK
'''.encode()
                        commands = commands.replace(b'halt -p\n', keyboard + b'halt -p\n')
                    proc.stdin.write(commands);proc.stdin.flush();started = True
            try:
                status = proc.wait(timeout=10)
            except subprocess.TimeoutExpired as error:
                raise RuntimeError('USB installer test timed out; see '+str(logpath)) from error
            assert status == 0, 'QEMU did not exit cleanly'
        for marker in (b'\nUSB_INSTALLER_SETS_OK\r\n',b'root on rd0a',b'umass0',
                       b'syncing disks... done',b'Attempting to power down...'):
            assert marker in output, 'missing '+repr(marker)
        assert (args.usb_controller+'0 at pci').encode() in output
        assert menu and started
        if args.require_usb_keyboard:
            assert keyboard_sent and b'\nUSB_KEYBOARD_OK\r\n' in output
            assert b'wskbd0 at ukbd0' in output
            print('USB_KEYBOARD_OK: injected USB key-down/up read through wskbd')
        if args.require_irq_diagnostic:
            for marker in (b'IRQ_DIAG round=3', b'USB_DIAG round=3'):
                assert marker in output, 'missing '+repr(marker)
        if args.require_irq_probe:
            sent = re.findall(rb'IRQ_PROBE vector=(\d+) source=virtual-msi sent=1', output)
            received = re.findall(rb'IRQ_PROBE round=3 vector=(\d+) source=virtual-msi sent=1 hits=1\r?\n', output)
            assert len(sent) == 1 and received == sent, 'one-shot IRQ probe did not complete'
        if args.require_console_diagnostic:
            for marker in (b'PHYSICAL_DIAG_DEVICES_END', b'PHYSICAL_DIAG_TIMER_OK',
                           b'PHYSICAL_DIAG_ALIVE: 3', b'PHYSICAL_DIAG_INPUT_OK'):
                assert marker in output, 'missing '+repr(marker)
        if args.require_acpi:
            assert b'EFI_ACPI_OK:' in output and b'mainbus0 at root: ACPI' in output
            assert b'EFI_RANDOM_OK:' in output and b'random: good seed from bootblocks' in output
        if args.controller_smoke:
            print('USB_CONTROLLER_SMOKE_OK: EFI boot, shell, boot-file hashes, USB reads and clean shutdown; full set hashes not checked')
        elif args.diagnostic_kernel:
            print('USB_DIAGNOSTIC_OK: EFI USB boot, pinned diagnostic kernel, existing set hashes and clean shutdown; not matching release media')
        else:
            print('USB_INSTALLER_OK: EFI USB boot, all local set hashes, duplicate boot files and clean shutdown')
        print(logpath)
    finally:
        if qmp_stream is not None:
            qmp_stream.close()
        if qmp_sock is not None:
            qmp_sock.close()
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill();proc.wait()
