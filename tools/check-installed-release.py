#!/usr/bin/env python3
"""Boot the fresh release installation through EFI and check native userland."""
import argparse
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import threading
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
parser.add_argument('--update-kernel', type=Path, help='install bsd and kernel.tgz from a matching native export, then relink')
parser.add_argument('--require-pf', action='store_true', help='require enabled PF, pflogd and CARP interface creation')
parser.add_argument('--disk', type=Path, default=root/'build/installed-release.img')
parser.add_argument('--log-prefix', default='installed-release')
args = parser.parse_args()
if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', args.log_prefix):
    parser.error('invalid log prefix')
if not args.disk.is_file():
    parser.error('installed disk does not exist')
update = b''
server = None
if args.update_kernel:
    for name in ('bsd', 'kernel.tgz'):
        if not (args.update_kernel/name).is_file():
            parser.error('missing update artifact: '+name)
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *_args):
            pass
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=str(args.update_kernel)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    update = b'mkdir -p /tmp/kernel-refresh\n'
    for name in ('bsd', 'kernel.tgz'):
        digest = hashlib.sha256((args.update_kernel/name).read_bytes()).hexdigest()
        update += (f'ftp -V -o /tmp/kernel-refresh/{name} http://10.0.2.2:{server.server_port}/{name}\n'
                   f'test "$(sha256 -q /tmp/kernel-refresh/{name})" = {digest}\n').encode()
    update += b'''tries=0
while pgrep -f '^(/bin/ksh )?/usr/libexec/reorder_kernel$' >/dev/null; do
    tries=$((tries+1)); test "$tries" -lt 60; sleep 1
done
install -F -m 700 /tmp/kernel-refresh/bsd /bsd
install -m 644 /tmp/kernel-refresh/kernel.tgz /usr/share/relink/kernel.tgz
sha256 -h /var/db/kernel.SHA256 /bsd
/usr/libexec/reorder_kernel
printf 'INSTALLED_UPDATE_OK\\n'
'''
with tempfile.TemporaryDirectory(prefix='installed-release-') as temp:
    variables = Path(temp)/'vars.fd'
    shutil.copyfile('/usr/share/qemu/edk2-loongarch64-vars.fd', variables)
    command = ['qemu-system-loongarch64', '-machine', 'virt', '-accel', 'kvm', '-cpu', 'host',
               '-m', '2048M', '-smp', '1', '-nographic', '-monitor', 'none', '-no-reboot',
               '-drive', 'if=pflash,format=raw,readonly=on,file=/usr/share/qemu/edk2-loongarch64-code.fd',
               '-drive', f'if=pflash,format=raw,file={variables}',
               '-drive', f'if=none,id=root,format=raw,file={args.disk.resolve()}',
               '-device', 'virtio-blk-pci,drive=root,addr=2,bootindex=1',
               '-netdev', 'user,id=net0', '-device', 'virtio-net-pci,netdev=net0,addr=3',
               '-object', 'rng-random,id=rng,filename=/dev/urandom', '-device', 'virtio-rng-pci,rng=rng,addr=0x1e']
    proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = bytearray()
    stage = 0
    log = root/'build'/f'{args.log_prefix}-test.log'
    try:
        with log.open('wb', buffering=0) as stream:
            deadline = time.monotonic()+600
            while time.monotonic() < deadline:
                if not select.select([proc.stdout], [], [], 0.2)[0]:
                    if proc.poll() is not None:
                        break
                    continue
                data = os.read(proc.stdout.fileno(), 65536)
                if not data:
                    break
                output.extend(data); stream.write(data)
                if b'Enter pathname of shell or RETURN for sh:' in output:
                    raise RuntimeError('installed disk unexpectedly entered single-user mode')
                if b'panic:' in output:
                    raise RuntimeError('installed kernel panic')
                answer = None
                if stage == 0 and re.search(rb'login: $', output):
                    answer = b'root\n'; stage = 1
                elif stage == 1 and re.search(rb'Password: *$', output):
                    answer = b'LoongArch-Test-Only\n'; stage = 2
                elif stage == 2 and re.search(rb'# $', output):
                    answer = b'''cat > /tmp/installed-release-check.sh <<'CHECK_END'
set -e
uname -a
test "$(arch -s)" = loongarch64
test "$(sysctl -n kern.osrelease)" = 8.0
test "$(hostname -s)" = loong-test
mount
df -h
ifconfig vio0
route -n get default
printf '#include <stdio.h>\\nint main(void) { puts("INSTALLED_COMPILER_OK"); return 0; }\\n' > /tmp/release-check.c
cc /tmp/release-check.c -o /tmp/release-check
/tmp/release-check
ps ax
printf 'INSTALLED_RELEASE_OK\\n'
CHECK_END
/bin/sh /tmp/installed-release-check.sh || echo INSTALLED_RELEASE_FAILED
shutdown -p now
'''
                    if update:
                        answer = answer.replace(b'ps ax\n', update + b'ps ax\n')
                    if args.require_pf:
                        answer = answer.replace(b'ps ax\n', b'''pfctl -si
pfctl -si | grep 'Status: Enabled'
pfctl -sr
rcctl check pflogd
ifconfig carp0 create
ifconfig carp0
ifconfig carp0 destroy
printf 'INSTALLED_PF_CARP_OK\\n'
ps ax
''')
                    stage = 3
                if answer is not None:
                    proc.stdin.write(answer); proc.stdin.flush()
            if proc.wait(timeout=5) != 0:
                raise RuntimeError('QEMU did not exit cleanly')
        for marker in (b'EFI_FFS_KERNEL:', b'\nINSTALLED_COMPILER_OK\r\n',
                       b'\nINSTALLED_RELEASE_OK\r\n', b'syncing disks... done', b'Attempting to power down...'):
            if marker not in output:
                raise RuntimeError('missing '+repr(marker))
        if b'\nINSTALLED_RELEASE_FAILED\r\n' in output:
            raise RuntimeError('installed checks failed')
        if update and b'\nINSTALLED_UPDATE_OK\r\n' not in output:
            raise RuntimeError('kernel update/relink did not complete')
        if args.require_pf and b'\nINSTALLED_PF_CARP_OK\r\n' not in output:
            raise RuntimeError('PF/CARP checks did not complete')
        print('INSTALLED_RELEASE_OK: EFI disk boot, multiuser login, network route and native compiler')
    finally:
        if server is not None:
            server.shutdown()
        if proc.poll() is None:
            proc.kill(); proc.wait()
