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
parser.add_argument('--accel', choices=('kvm', 'tcg'), default='kvm')
parser.add_argument('--kernel-irqchip', choices=('on', 'off'), default='on',
                    help='KVM interrupt-controller location; CPU acceleration remains KVM')
parser.add_argument('--kernel', type=Path, default=root / 'build/bsd.installer.native')
parser.add_argument('--efi-media', type=Path)
parser.add_argument('--prepare-disk', action='store_true', help='exercise installer disk/boot hooks on a fresh disposable disk')
parser.add_argument('--save-disk', type=Path, help='retain the prepared test disk after successful clean shutdown')
parser.add_argument('--https-port', type=int, help='local host HTTPS payload server reached through QEMU networking')
parser.add_argument('--tls-ca', type=Path)
parser.add_argument('--payload-sha256')
parser.add_argument('--nic-device', choices=('virtio', 'e1000', 'e1000e', 'rtl8139'), default='virtio')
parser.add_argument('--log-prefix', default='installer-boot')
args = parser.parse_args()
if args.kernel_irqchip == 'off' and args.accel != 'kvm':
    parser.error('--kernel-irqchip off requires --accel kvm')
nic_model, nic_interface = {
    'virtio': ('virtio-net-pci', 'vio0'),
    'e1000': ('e1000', 'em0'),
    'e1000e': ('e1000e', 'em0'),
    'rtl8139': ('rtl8139', 're0'),
}[args.nic_device]
if args.prepare_disk and not args.efi_media:
    parser.error('--prepare-disk requires the GPT/FFS installer --efi-media')
if args.save_disk and not args.prepare_disk:
    parser.error('--save-disk requires --prepare-disk')
if any((args.https_port, args.tls_ca, args.payload_sha256)):
    if not (args.https_port and args.tls_ca and args.payload_sha256) or args.prepare_disk:
        parser.error('HTTPS checks require port, CA and digest, without --prepare-disk')
    if not 1 <= args.https_port <= 65535 or not re.fullmatch('[a-f0-9]{64}', args.payload_sha256):
        parser.error('invalid HTTPS port or SHA256 digest')
    certificate = args.tls_ca.read_bytes()
    if not re.fullmatch(rb'-----BEGIN CERTIFICATE-----\r?\n[A-Za-z0-9+/=\r\n]+-----END CERTIFICATE-----\r?\n', certificate):
        parser.error('--tls-ca must contain one PEM certificate')
if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', args.log_prefix):
    parser.error('--log-prefix must be a filename prefix')
log = root / 'build' / f'{args.log_prefix}-test.log'
with tempfile.TemporaryDirectory(prefix='installer-boot-') as temp:
    accelerator = f'kvm,kernel-irqchip={args.kernel_irqchip}' if args.accel == 'kvm' else args.accel
    command = [args.qemu, '-machine', 'virt', '-accel', accelerator, '-cpu', 'host' if args.accel == 'kvm' else 'la464',
               '-m', '1024M', '-smp', '1', '-nographic', '-monitor', 'none',
               '-nic', 'none', '-no-reboot']
    if args.https_port:
        command += ['-netdev', 'user,id=net0', '-device', f'{nic_model},netdev=net0,addr=3']
    if args.prepare_disk:
        disk = Path(temp) / 'target.img'
        with disk.open('wb') as stream:
            stream.truncate(512 * 1024 * 1024)
        command += ['-drive', f'if=none,id=target,format=raw,file={disk}',
                    '-device', 'virtio-blk-pci,drive=target,addr=2']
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
                if b'splassert:' in output:
                    raise RuntimeError('installer kernel interrupt-priority assertion')
                if not shell_answered and b'Enter pathname of shell or RETURN for sh:' in output:
                    proc.stdin.write(b'\n'); proc.stdin.flush()
                    shell_answered = True
                if not menu_answered and b'(I)nstall, (U)pgrade, (A)utoinstall or (S)hell?' in output:
                    proc.stdin.write(b's\n'); proc.stdin.flush()
                    menu_answered = True
                if menu_answered and not checked and re.search(rb'(?:^|[\r\n])# $', output):
                    commands = b"set -e; test \"$(arch -s)\" = loongarch64; test \"$(sysctl -n kern.osrelease)\" = 8.0; test -c /dev/console; test -b /dev/rd0a; test -s /install.sub; print -r -- 'installer root write' > /tmp/boot-check; test \"$(cat /tmp/boot-check)\" = 'installer root write'; print -r -- INSTALLER_SHELL_OK\n"
                    if args.https_port:
                        commands += b'''ifconfig @NIC@ inet autoconf
tries=0; while ! ifconfig @NIC@ | grep -q 'inet 10.0.2.15 '; do tries=$((tries+1)); test "$tries" -lt 30; sleep 1; done
tries=0; while ! route -n get default > /tmp/route-check; do tries=$((tries+1)); test "$tries" -lt 30; sleep 1; done
grep 'gateway: 10.0.2.2' /tmp/route-check
print -r -- INSTALLER_DHCP_OK
cat > /tmp/test-ca.pem <<'INSTALLER_TEST_CA_END'
'''.replace(b'@NIC@', nic_interface.encode()) + certificate + b'INSTALLER_TEST_CA_END\n'
                        url = f'https://10.0.2.2:{args.https_port}/8.0/loongarch64/port-check'
                        commands += (f"if ftp -V -o /tmp/untrusted '{url}'; then print -r -- INSTALLER_TLS_UNEXPECTED_TRUST; halt -p; fi\n"
                                     "print -r -- INSTALLER_TLS_REJECT_OK\n"
                                     f"ftp -V -S cafile=/tmp/test-ca.pem -o /tmp/download '{url}'\n"
                                     f"test \"$(sha256 -q /tmp/download)\" = '{args.payload_sha256}'\n"
                                     "print -r -- INSTALLER_HTTPS_OK\n").encode()
                    if args.prepare_disk:
                        commands += b'''cd /dev; sh MAKEDEV sd0 sd1; cd /
ls -l /dev/rsd0c /dev/rsd1c
. /install.md
ROOTDISK=sd0; ask() { resp=whole; }
mkdir -p /tmp/i
disklabel_autolayout() {
    print -r -- '/ *' | disklabel -wAT- "$1" || return
    print -r -- 'layout written' > "$2"
}
md_prep_disklabel sd0
newfs -O 2 -m 0 /dev/rsd0a
mount -t ffs /dev/sd0a /mnt
print -r -- 'installer target persistence' > /mnt/check
mkdir -p /mnt/usr/mdec
mount -t msdos -r /dev/sd1i /mnt2
cp /mnt2/efi/boot/bootloongarch64.efi /mnt/usr/mdec/BOOTLOONGARCH64.EFI
umount /mnt2
mount -t ffs -r /dev/sd1a /mnt2
cp /mnt2/bsd /mnt/bsd
umount /mnt2
md_installboot sd0
umount /mnt
fsck_ffs -fn /dev/rsd0a
mount -t ffs -r /dev/sd0a /mnt
test "$(cat /mnt/check)" = 'installer target persistence'
test -s /mnt/bsd
mount -t msdos -r /dev/sd0i /mnt2
test "$(sha256 -q /mnt/usr/mdec/BOOTLOONGARCH64.EFI)" = "$(sha256 -q /mnt2/efi/boot/bootloongarch64.efi)"
umount /mnt2; umount /mnt
print -r -- INSTALLER_DISK_OK
'''
                    proc.stdin.write(commands + b'halt -p\n')
                    proc.stdin.flush()
                    checked = True
            assert proc.wait(timeout=5) == 0, 'QEMU did not exit cleanly'
        for marker in (b'root on rd0a', b'Welcome to the OpenBSD/loongarch64 8.0 installation program.',
                       b'\nINSTALLER_SHELL_OK\r\n', b'syncing disks... done',
                       b'Attempting to power down...'):
            assert marker in output, f'missing {marker!r}'
        assert menu_answered and checked
        if args.https_port:
            for marker in (b'INSTALLER_DHCP_OK', b'INSTALLER_TLS_REJECT_OK', b'INSTALLER_HTTPS_OK'):
                assert b'\n' + marker + b'\r\n' in output
            assert b'certificate verification failed: self signed certificate' in output, 'missing certificate rejection diagnostic'
        if args.prepare_disk:
            assert b'sd0: 512MB' in output and b'sd1: 64MB' in output
            assert b'\nINSTALLER_DISK_OK\r\n' in output
            assert b'Phase 5 - Check Cyl groups' in output
            for diagnostic in (b'UNEXPECTED INCONSISTENCY', b'CORRECT?', b'FIX?', b'SALVAGE?'):
                assert diagnostic not in output
        if args.efi_media:
            assert b'EFI_FFS_KERNEL:' in output
            assert b'EFI_RANDOM_OK:' in output and b'random: good seed from bootblocks' in output
            assert b'warning: no entropy supplied' not in output
        if args.save_disk:
            shutil.copyfile(disk, args.save_disk)
        if args.prepare_disk:
            print('INSTALLER_DISK_OK: MD GPT/ESP hooks, FFS2, loader hash and clean filesystem checks')
        print(f'INSTALLER_BOOT_OK: menu, LoongArch shell, embedded-root writes and clean shutdown; {log}')
    except Exception as error:
        raise SystemExit(f'{error}; inspect {log}') from error
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
