#!/usr/bin/env python3
"""Install local development sets with the unmodified installer in a KVM guest."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
import select
import shutil
import subprocess
import tempfile
import threading
import time

def console_relink_ok(output):
    lines = bytes(output).replace(b'\r', b'').split(b'\n')
    return (b'Relinking to create unique kernel... done.' in lines and
            b'Relinking to create unique kernel... failed.' not in lines)


root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--upgrade-from', type=Path, help='copy an existing installed disk and exercise the installer upgrade path')
parser.add_argument('--with-xenocara', action='store_true', help='also require and install all four Xenocara sets')
parser.add_argument('--usb-sets', action='store_true',
                    help='boot --media as USB storage and install its local sets without a NIC')
parser.add_argument('--release', type=Path, default=root/'build/release')
parser.add_argument('--media', type=Path, default=root/'build/installer-miniroot80.img')
parser.add_argument('--disk', type=Path, default=root/'build/installed-release.img')
parser.add_argument('--log-prefix', default='release-install')
parser.add_argument('--kernel-irqchip', choices=('on', 'off'), default='on',
                    help='KVM interrupt-controller location; CPU acceleration remains KVM')
args = parser.parse_args()
if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', args.log_prefix):
    parser.error('invalid log prefix')
if args.disk.exists():
    parser.error('target disk already exists; select a new test disk')
if args.upgrade_from and not args.upgrade_from.is_file():
    parser.error('upgrade source disk does not exist')
mode = 'upgrade' if args.upgrade_from else 'install'
result = 'RELEASE_' + mode.upper()
release = args.release/'8.0/loongarch64'
files = ('bsd', 'base80.tgz', 'comp80.tgz', 'man80.tgz', 'game80.tgz')
if (release/'bsd.rd').is_file():
    files += ('bsd.rd',)
if args.with_xenocara:
    files += ('xbase80.tgz', 'xfont80.tgz', 'xserv80.tgz', 'xshare80.tgz')
for name in files:
    if not (release/name).is_file():
        parser.error('missing release artifact: '+name)
# Upstream accepts an ls-style index for locally built, unsigned sets.
if not args.usb_sets:
    (release/'index.txt').write_text(''.join('0 '+name+'\n' for name in files))
class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass
with ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=str(args.release))) as server, tempfile.TemporaryDirectory(prefix='release-install-') as temp:
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_port
    network_response = ('Which network interface = done\n' if args.usb_sets else
                        'Which network interface = vio0\n'
                        'IPv4 address for vio0 = autoconf\n'
                        'IPv6 address for vio0 = none\n'
                        'Which network interface = done\n')
    sets_response = (f'''Location of sets = disk
Is the disk partition already mounted = no
Which disk contains the {mode} media = sd1
Which sd1 partition has the {mode} sets = i
Pathname to the sets = 8.0/loongarch64
''' if args.usb_sets else f'''Location of sets = http
HTTP Server = http://10.0.2.2:{port}
Server directory = 8.0/loongarch64
''')
    response = f'''System hostname = loong-test
{network_response}DNS domain name = test.invalid
Password for root account = LoongArch-Test-Only
Start sshd(8) by default = yes
Setup a user = no
Allow root ssh login = no
What timezone are you in = UTC
Which disk is the root disk = sd0
Use (W)hole disk or (E)dit the GPT = whole
{sets_response}Use sets found here anyway = yes
Set name(s) = {' '.join(files)}
Set name(s) = done
Continue without verification = yes
Location of sets = done
'''
    variables = Path(temp)/'vars.fd'
    shutil.copyfile('/usr/share/qemu/edk2-loongarch64-vars.fd', variables)
    if args.upgrade_from:
        subprocess.run(['cp', '--reflink=auto', '--sparse=always', '--',
                        str(args.upgrade_from), str(args.disk)], check=True)
    else:
        with args.disk.open('xb') as stream:
            stream.truncate(8 * 1024**3)
    command = ['qemu-system-loongarch64', '-machine', 'virt', '-accel',
               f'kvm,kernel-irqchip={args.kernel_irqchip}', '-cpu', 'host',
               '-m', '2048M', '-smp', '1', '-nographic', '-monitor', 'none', '-no-reboot',
               '-drive', 'if=pflash,format=raw,readonly=on,file=/usr/share/qemu/edk2-loongarch64-code.fd',
               '-drive', f'if=pflash,format=raw,file={variables}',
               '-drive', f'if=none,id=target,format=raw,file={args.disk.resolve()}',
               '-device', 'virtio-blk-pci,drive=target,addr=2',
               '-drive', f'if=none,id=media,format=raw,readonly=on,file={args.media.resolve()}']
    if args.usb_sets:
        command += ['-device', 'qemu-xhci,id=xhci,addr=6',
                    '-device', 'usb-storage,drive=media,bus=xhci.0,bootindex=1',
                    '-nic', 'none']
    else:
        command += ['-device', 'virtio-blk-pci,drive=media,addr=0x1f,bootindex=1',
                    '-netdev', 'user,id=net0', '-device', 'virtio-net-pci,netdev=net0,addr=3']
    command += ['-object', 'rng-random,id=rng,filename=/dev/urandom',
                '-device', 'virtio-rng-pci,rng=rng,addr=0x1e']
    log = root/'build'/f'{args.log_prefix}-test.log'
    proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = bytearray()
    menu = started = False
    try:
        with log.open('wb', buffering=0) as stream:
            deadline = time.monotonic()+1200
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
                if b'Failed to prepare the EFI System partition' in output:
                    raise RuntimeError('installer could not prepare the target EFI partition')
                if b'panic:' in output:
                    raise RuntimeError('installer kernel panic')
                if not menu and re.search(rb'(?:^|[\r\n])[^\r\n]*login: $', output):
                    raise RuntimeError('booted an installed system instead of the selected installer media')
                if not menu and b'(I)nstall, (U)pgrade, (A)utoinstall or (S)hell?' in output:
                    proc.stdin.write(b's\n'); proc.stdin.flush(); menu = True
                if menu and not started and re.search(rb'(?:^|[\r\n])# $', output):
                    script = "cat > /tmp/install.conf <<'RESPONSE_END'\n"+response+"RESPONSE_END\n"
                    script += f"if /{mode} -a -f /tmp/install.conf; then echo {result}_OK; else echo {result}_FAILED; fi\nhalt -p\n"
                    proc.stdin.write(script.encode()); proc.stdin.flush(); started = True
            if proc.wait(timeout=5) != 0:
                raise RuntimeError('QEMU did not exit cleanly')
        for marker in (('\n'+result+'_OK\r\n').encode(), b'CONGRATULATIONS!', b'syncing disks... done', b'Attempting to power down...'):
            if marker not in output:
                raise RuntimeError('missing '+repr(marker))
        if not console_relink_ok(output):
            raise RuntimeError('installer kernel relinking did not complete successfully')
        if args.usb_sets and (b'umass0' not in output or b'vio0 at' in output):
            raise RuntimeError('expected USB storage and no network interface')
        for name in files:
            if not re.search(rb'Installing\s+' + re.escape(name.encode()) + rb'\s+100%', output):
                raise RuntimeError('missing completed set extraction: '+name)
        print(result+'_OK: normal '+mode+' completed on', args.disk)
    finally:
        if proc.poll() is None:
            proc.kill(); proc.wait()
        server.shutdown(); thread.join(timeout=5)
