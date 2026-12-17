#!/usr/bin/env python3
"""Boot the fresh release installation through EFI and check native userland."""
import argparse
import json
import socket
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
import tarfile
import time

def console_line(output, marker):
    """Match a complete line despite mixed kernel LF/CR and tty CR/LF output."""
    return marker in bytes(output).replace(b'\r', b'').split(b'\n')[:-1]

def kernel_archive_config(path):
    """Identify the single configuration in a native relink export."""
    names = set()
    files = set()
    configs = set()
    with tarfile.open(path, 'r:gz') as archive:
        for member in archive:
            parts = member.name.rstrip('/').split('/')
            if (len(parts) not in (1, 2) or
                    parts[0] not in ('GENERIC', 'GENERIC.MP', 'DRIVERS', 'DRIVERS.GPU', 'SERVICES', 'DEBUGGER') or
                    any(part in ('', '.', '..') for part in parts) or
                    not (member.isfile() or member.isdir()) or
                    (len(parts) == 1 and not member.isdir())):
                raise ValueError('invalid relink archive member: '+member.name)
            if member.name in names:
                raise ValueError('duplicate relink archive member: '+member.name)
            configs.add(parts[0])
            names.add(member.name)
            if member.isfile():
                files.add(member.name)
    if len(configs) != 1:
        raise ValueError('relink archive must contain exactly one configuration')
    config = configs.pop()
    for name in ('Makefile', 'ld.script', 'makegap.sh'):
        if config+'/'+name not in files:
            raise ValueError('missing relink artifact: '+name)
    if not any(name.startswith(config+'/') and name.endswith('.o') for name in files):
        raise ValueError('relink archive has no kernel objects')
    return config


root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--prune-old-kernel-configs', action='store_true',
                    help='with --update-kernel, remove other known relink configuration directories in the disposable guest')
parser.add_argument('--check-script', type=Path, help='additional shell checks to run inside the disposable installed guest')
parser.add_argument('--check-files', type=Path, help='files served to the extra script at CHECK_HTTP_ROOT')
parser.add_argument('--usb-input', action='store_true', help='verify xHCI USB keyboard and mouse events injected through QMP')
parser.add_argument('--gpu-frame', type=Path, help='attach virtio GPU, compile/run framebuffer checks and save verified PNG')
parser.add_argument('--graphical-console', action='store_true',
                    help='test graphical firmware through a private VNC socket while retaining serial I/O; requires --gpu-frame')
parser.add_argument('--xenodm-login', action='store_true',
                    help='enter disposable desktop-test credentials through USB into the xenodm check')
parser.add_argument('--x11-frame', type=Path, help='also verify Xorg scanout from an extra script running x11-draw-check --hold')
parser.add_argument('--x11-input', action='store_true', help='verify QMP keyboard/mouse events delivered through Xorg')
parser.add_argument('--audio-wav', type=Path, help='attach QEMU HD Audio and capture playback to a new host WAV file')
parser.add_argument('--debug-qmp', action='store_true',
                    help='expose a temporary local QMP socket for diagnostic queries')
parser.add_argument('--audio-debug', action='store_true', help='log QEMU HD Audio controller and codec diagnostics')
parser.add_argument('--update-kernel', type=Path, help='install a native kernel export; relink now if the running configuration matches, otherwise on next boot')
parser.add_argument('--require-nfs', action='store_true', help='test native NFSv2/v3 server and client over loopback')
parser.add_argument('--require-ksyms', action='store_true', help='require EFI symbol handoff, /dev/ksyms and kvm_mkdb')
parser.add_argument('--require-pf-traffic', action='store_true', help='verify allowed, blocked and restored TCP transfers through PF')
parser.add_argument('--require-pf', action='store_true', help='require enabled PF, pflogd and CARP interface creation')
parser.add_argument('--cpus', type=int, choices=(1, 2, 4), default=1,
                    help='exposed QEMU CPUs; does not enable kernel SMP')
parser.add_argument('--memory-mib', type=int, default=2048,
                    help='guest RAM in MiB (default: 2048)')
parser.add_argument('--disk', type=Path, default=root/'build/installed-release.img')
parser.add_argument('--data-disk', type=Path, help='attach an existing writable secondary virtio disk for build storage')
parser.add_argument('--log-prefix', default='installed-release')
parser.add_argument('--timeout', type=int, metavar='SECONDS',
                    help='guest run limit; 0 is unlimited (default: 0 with --check-script, otherwise 600)')
parser.add_argument('--kernel-irqchip', choices=('on', 'off'), default='on',
                    help='KVM interrupt-controller location; CPU acceleration remains KVM')
args = parser.parse_args()
if args.memory_mib < 128:
    parser.error('--memory-mib must be at least 128')
if args.timeout is None:
    args.timeout = 0 if args.check_script else 600
if args.timeout < 0:
    parser.error('--timeout must be nonnegative')
if args.gpu_frame and (args.gpu_frame.exists() or args.update_kernel):
    parser.error('--gpu-frame requires a new output path and a separate post-update boot')
if args.graphical_console and not args.gpu_frame:
    parser.error('--graphical-console requires --gpu-frame')
if args.xenodm_login and (not args.graphical_console or not args.usb_input or not args.check_script):
    parser.error('--xenodm-login requires --graphical-console, --usb-input and --check-script')
if args.x11_frame and (not args.gpu_frame or not args.check_script or
                       args.x11_frame.exists() or
                       args.x11_frame.resolve() == args.gpu_frame.resolve()):
    parser.error('--x11-frame requires --gpu-frame, --check-script and a distinct new output path')
if args.usb_input and args.update_kernel:
    parser.error('--usb-input requires a separate post-update boot')
if args.x11_input and (not args.x11_frame or not args.usb_input):
    parser.error('--x11-input requires --x11-frame and --usb-input')
if args.audio_wav and args.audio_wav.exists():
    parser.error('--audio-wav must name a new file')
if args.audio_debug and not args.audio_wav:
    parser.error('--audio-debug requires --audio-wav')
if args.check_files and (not args.check_script or args.update_kernel):
    parser.error('--check-files requires --check-script and cannot accompany --update-kernel')
if args.require_pf_traffic:
    args.require_pf = True
if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', args.log_prefix):
    parser.error('invalid log prefix')
if not args.disk.is_file():
    parser.error('installed disk does not exist')
if args.data_disk and (not args.data_disk.is_file() or args.data_disk.samefile(args.disk)):
    parser.error('--data-disk must be an existing disk distinct from the boot disk')
if args.prune_old_kernel_configs and not args.update_kernel:
    parser.error('--prune-old-kernel-configs requires --update-kernel')
update = b''
server = None
requests = []
extra_script = args.check_script.read_bytes() if args.check_script else None
installed_command = None
payload = bytes((i * 37 + i // 251) & 255 for i in range(256 * 1024))
if args.update_kernel:
    for name in ('bsd', 'kernel.tgz'):
        if not (args.update_kernel/name).is_file():
            parser.error('missing update artifact: '+name)
    try:
        update_config = kernel_archive_config(args.update_kernel/'kernel.tgz')
    except (OSError, ValueError, tarfile.TarError) as error:
        parser.error(str(error))
# Large combined checks exceed the serial terminal input queue. Transfer the
# generated command script over the guest network and verify it before running.
class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/installed-command.sh' and installed_command is not None:
            self.send_response(200)
            self.send_header('Content-Length', str(len(installed_command)))
            self.end_headers()
            self.wfile.write(installed_command)
        elif self.path == '/extra-check.sh' and extra_script is not None:
            self.send_response(200)
            self.send_header('Content-Length', str(len(extra_script)))
            self.end_headers()
            self.wfile.write(extra_script)
        elif self.path.startswith("/pf-"):
            requests.append(self.path)
            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        else:
            super().do_GET()
    def log_message(self, *_args):
        pass
server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=str(args.check_files or args.update_kernel or root/'build/generic-export')))
threading.Thread(target=server.serve_forever, daemon=True).start()
if args.update_kernel:
    update = b'mkdir -p /tmp/kernel-refresh\n'
    for name in ('bsd', 'kernel.tgz'):
        digest = hashlib.sha256((args.update_kernel/name).read_bytes()).hexdigest()
        update += (f'ftp -V -o /tmp/kernel-refresh/{name} http://10.0.2.2:{server.server_port}/{name}\n'
                   f'test "$(sha256 -q /tmp/kernel-refresh/{name})" = {digest}\n').encode()
    update += b'''tries=0
while pgrep -f '^(/bin/ksh )?/usr/libexec/reorder_kernel$' >/dev/null; do
    tries=$((tries+1)); test "$tries" -lt 300; sleep 1
done
# PRUNE_OLD_KERNEL_CONFIGS
install -F -m 700 /tmp/kernel-refresh/bsd /bsd
install -m 644 /tmp/kernel-refresh/kernel.tgz /usr/share/relink/kernel.tgz
sha256 -h /var/db/kernel.SHA256 /bsd
running_config=$(sysctl -n kern.osversion)
running_config=${running_config%#*}
if test "$running_config" = @UPDATE_CONFIG@; then
    /usr/libexec/reorder_kernel
else
    printf 'INSTALLED_RELINK_DEFERRED: boot @UPDATE_CONFIG@ before relinking\\n'
fi
printf 'INSTALLED_UPDATE_OK\\n'
'''
    if args.prune_old_kernel_configs:
        update = update.replace(b'# PRUNE_OLD_KERNEL_CONFIGS', b'''# Both new artifacts have been downloaded and hash-verified, and rc's
# relinker has stopped. Keep the incoming configuration and unrelated paths.
for old_config in GENERIC GENERIC.MP DRIVERS DRIVERS.GPU SERVICES DEBUGGER; do
    test "$old_config" != @UPDATE_CONFIG@ || continue
    old_dir=/usr/share/relink/kernel/$old_config
    test ! -L "$old_dir"
    if test -d "$old_dir"; then
        rm -rf "$old_dir"
        printf 'INSTALLED_OLD_RELINK_REMOVED: %s\\n' "$old_config"
    fi
done
''')
    update = update.replace(b'@UPDATE_CONFIG@', update_config.encode())
with tempfile.TemporaryDirectory(prefix='installed-release-') as temp:
    variables = Path(temp)/'vars.fd'
    shutil.copyfile('/usr/share/qemu/edk2-loongarch64-vars.fd', variables)
    command = ['qemu-system-loongarch64', '-machine', 'virt', '-accel', f'kvm,kernel-irqchip={args.kernel_irqchip}', '-cpu', 'host',
               '-m', f'{args.memory_mib}M', '-smp', str(args.cpus), '-nographic', '-monitor', 'none', '-no-reboot',
               '-drive', 'if=pflash,format=raw,readonly=on,file=/usr/share/qemu/edk2-loongarch64-code.fd',
               '-drive', f'if=pflash,format=raw,file={variables}',
               '-drive', f'if=none,id=root,format=raw,file={args.disk.resolve()}',
               '-device', 'virtio-blk-pci,drive=root,addr=2,bootindex=1',
               '-netdev', 'user,id=net0', '-device', 'virtio-net-pci,netdev=net0,addr=3',
               '-object', 'rng-random,id=rng,filename=/dev/urandom', '-device', 'virtio-rng-pci,rng=rng,addr=0x1e']
    if args.graphical_console:
        command.remove('-nographic')
        command += ['-vnc', f'unix:{temp}/display', '-serial', 'stdio']
    if args.data_disk:
        command += ['-drive', f'if=none,id=data,format=raw,file={args.data_disk.resolve()}',
                    '-device', 'virtio-blk-pci,drive=data,addr=7']
    if args.audio_wav:
        audio_debug = ',debug=2' if args.audio_debug else ''
        command += ['-audiodev', f'wav,id=audio,path={args.audio_wav.resolve()},out.frequency=48000,out.channels=2,out.format=s16',
                    '-device', 'ich9-intel-hda,addr=4' + audio_debug,
                    '-device', 'hda-output,audiodev=audio' + audio_debug]
    gpu_captured = False
    x11_captured = False
    if args.gpu_frame or args.usb_input or args.debug_qmp:
        endpoint = str(Path(temp)/'qmp')
        command += ['-qmp', f'unix:{endpoint},server=on,wait=off']
        if args.debug_qmp:
            print('INSTALLED_QMP_SOCKET:', endpoint, flush=True)
    if args.gpu_frame:
        command += ['-device', 'virtio-gpu-pci,addr=5']
    if args.usb_input:
        command += ['-device', 'qemu-xhci,id=xhci,addr=6',
                    '-device', 'usb-kbd,bus=xhci.0', '-device', 'usb-mouse,bus=xhci.0']
    input_phase = 0
    x11_input_phase = 0
    xenodm_login_sent = False
    def qmp_command(name, arguments):
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(10)
            sock.connect(endpoint)
            with sock.makefile('rb') as qmp_stream:
                assert 'QMP' in json.loads(qmp_stream.readline())
                for command_name, command_args in [('qmp_capabilities', {}), (name, arguments)]:
                    sock.sendall((json.dumps({'execute': command_name,
                        'arguments': command_args}) + '\n').encode())
                    while True:
                        event = json.loads(qmp_stream.readline())
                        if 'error' in event:
                            raise RuntimeError(event)
                        if 'return' in event:
                            break

    proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = bytearray()
    stage = 0
    log = root/'build'/f'{args.log_prefix}-test.log'
    try:
        with log.open('wb', buffering=0) as stream:
            deadline = time.monotonic() + args.timeout if args.timeout else None
            while deadline is None or time.monotonic() < deadline:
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
                if b'splassert:' in output:
                    raise RuntimeError('installed kernel interrupt-priority assertion')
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
# OPTIONAL_INSTALLED_CHECKS
ps ax
printf 'INSTALLED_RELEASE_OK\\n'
CHECK_END
/bin/sh /tmp/installed-release-check.sh || echo INSTALLED_RELEASE_FAILED
# Wait even when a check failed: rc's asynchronous relink must finish before
# shutdown, otherwise the fixture itself introduces another failure.
(
set -e
tries=0
while pgrep -f '^(/bin/ksh )?/usr/libexec/reorder_kernel$' >/dev/null; do
    tries=$((tries+1)); test "$tries" -lt 300; sleep 1
done
) || echo INSTALLED_RELEASE_FAILED
shutdown -p now
'''
                    if update:
                        answer = answer.replace(b'# OPTIONAL_INSTALLED_CHECKS\n', update + b'# OPTIONAL_INSTALLED_CHECKS\n')
                    if args.require_pf:
                        answer = answer.replace(b'# OPTIONAL_INSTALLED_CHECKS\n', b'''pfctl -si
pfctl -si | grep 'Status: Enabled'
pfctl -sr
rcctl check pflogd
ifconfig carp0 create
ifconfig carp0
ifconfig carp0 destroy
printf 'INSTALLED_PF_CARP_OK\\n'
# OPTIONAL_INSTALLED_CHECKS
''')
                    if args.require_pf_traffic:
                        port = server.server_port
                        digest = hashlib.sha256(payload).hexdigest()
                        traffic = f'''ftp -w 5 -V -o /tmp/pf-before http://10.0.2.2:{port}/pf-before
test "$(sha256 -q /tmp/pf-before)" = {digest}
trap 'pfctl -f /etc/pf.conf' EXIT
printf 'set skip on lo\\nblock return out quick on vio0 proto tcp to 10.0.2.2 port {port} label "loong-pf-block"\\npass out all\\n' > /tmp/pf-traffic.conf
pfctl -nf /tmp/pf-traffic.conf
pfctl -f /tmp/pf-traffic.conf
pfctl -k 10.0.2.15 -k 10.0.2.2
if ftp -w 3 -V -o /tmp/pf-blocked http://10.0.2.2:{port}/pf-blocked; then
    echo 'PF incorrectly allowed blocked connection'
    exit 1
fi
pfctl -vvsr
pfctl -f /etc/pf.conf
trap - EXIT
ftp -w 5 -V -o /tmp/pf-after http://10.0.2.2:{port}/pf-after
test "$(sha256 -q /tmp/pf-after)" = {digest}
printf 'INSTALLED_PF_TRAFFIC_OK\\n'
'''.encode()
                        answer = answer.replace(b'# OPTIONAL_INSTALLED_CHECKS\n', traffic + b'# OPTIONAL_INSTALLED_CHECKS\n')
                    if args.require_nfs:
                        nfs_script = (root/'bootstrap/user/nfs-check.sh').read_bytes()
                        answer = answer.replace(b'# OPTIONAL_INSTALLED_CHECKS\n', nfs_script + b'\n# OPTIONAL_INSTALLED_CHECKS\n')
                    if args.require_ksyms:
                        answer = answer.replace(b'# OPTIONAL_INSTALLED_CHECKS\n', b'''dd if=/dev/ksyms of=/tmp/ksyms.elf bs=64k
nm /tmp/ksyms.elf > /tmp/ksyms.names
grep ' main$' /tmp/ksyms.names
mkdir -p /tmp/ksyms-db
kvm_mkdb -v -o /tmp/ksyms-db /dev/ksyms
test -s /tmp/ksyms-db/kvm_ksyms.db
printf 'INSTALLED_KSYMS_OK\\n'
# OPTIONAL_INSTALLED_CHECKS
''')
                    if args.gpu_frame:
                        gpu_source = (root/'bootstrap/user/gpu-check.c').read_bytes()
                        gpu_script = (b'(cd /dev && sh MAKEDEV ttyC0)\n'
                            b"cat > /tmp/gpu-check.c <<'GPU_SOURCE_END'\n" + gpu_source +
                            b'GPU_SOURCE_END\ncc -O2 -Wall -Wextra -Werror /tmp/gpu-check.c -o /tmp/gpu-check\n'
                            b'/tmp/gpu-check\n# OPTIONAL_INSTALLED_CHECKS\n')
                        answer = answer.replace(b'# OPTIONAL_INSTALLED_CHECKS\n', gpu_script)
                    if args.usb_input:
                        source = (root/'bootstrap/user/usb-input-check.c').read_bytes()
                        script = (b'(cd /dev && sh MAKEDEV wskbd0 wsmouse0)\n'
                            b"cat > /tmp/usb-input-check.c <<'USB_SOURCE_END'\n" + source +
                            b'USB_SOURCE_END\ncc -O2 -Wall -Wextra -Werror /tmp/usb-input-check.c -o /tmp/usb-input-check\n'
                            b'/tmp/usb-input-check\n# OPTIONAL_INSTALLED_CHECKS\n')
                        answer = answer.replace(b'# OPTIONAL_INSTALLED_CHECKS\n', script)
                    if args.check_script:
                        digest = hashlib.sha256(extra_script).hexdigest()
                        extra = (f'ftp -V -o /tmp/extra-check.sh http://10.0.2.2:{server.server_port}/extra-check.sh\n'
                                 f'test "$(sha256 -q /tmp/extra-check.sh)" = {digest}\n'
                                 f'XENODM_LOGIN={int(args.xenodm_login)} CHECK_HTTP_ROOT=http://10.0.2.2:{server.server_port} /bin/sh -e /tmp/extra-check.sh\n'
                                 "printf 'INSTALLED_EXTRA_CHECK_OK\\n'\n").encode()
                        answer = answer.replace(b'# OPTIONAL_INSTALLED_CHECKS\n', extra)
                    if args.gpu_frame:
                        # The GPU client reads one host acknowledgement from the
                        # terminal. Do not queue the shell's shutdown line yet.
                        assert answer.endswith(b'shutdown -p now\n')
                        answer = answer.removesuffix(b'shutdown -p now\n')
                    installed_command = answer
                    digest = hashlib.sha256(installed_command).hexdigest()
                    answer = (f'ftp -w 10 -V -o /tmp/installed-command.sh '
                              f'http://10.0.2.2:{server.server_port}/installed-command.sh && '
                              f'test "$(sha256 -q /tmp/installed-command.sh)" = {digest} && '
                              '/bin/sh /tmp/installed-command.sh\n').encode()
                    # An offline installation has no hostname.vio0. Bring up
                    # only that newly attached test NIC before fetching checks;
                    # retain normal boot-network validation when configured.
                    answer = b'''if test ! -e /etc/hostname.vio0; then
ifconfig vio0 inet autoconf
tries=0; while ! route -n get default >/dev/null 2>&1; do
tries=$((tries+1)); test "$tries" -lt 60 || break; sleep 1
done
fi
''' + answer
                    stage = 3
                elif args.gpu_frame and stage == 3 and any(console_line(output, marker) for marker in
                        (b'INSTALLED_RELEASE_OK', b'INSTALLED_RELEASE_FAILED')):
                    answer = b'shutdown -p now\n'
                    stage = 4
                if args.gpu_frame and not gpu_captured and console_line(output, b'GPU_FRAME_READY'):
                    from framebuffer_check import check_color_bars
                    capture = Path(temp)/'gpu.ppm'
                    qmp_command('screendump', {'filename': str(capture)})
                    check_color_bars(capture, args.gpu_frame)
                    gpu_captured = True
                    proc.stdin.write(b'\n'); proc.stdin.flush()
                if args.x11_frame and not x11_captured and console_line(output, b'X11_FRAME_READY'):
                    from framebuffer_check import check_color_bars
                    capture = Path(temp)/'x11.ppm'
                    # XSync confirms server rendering; shadow framebuffer
                    # updates may reach scanout on the next server iteration.
                    scanout_deadline = time.monotonic() + 5
                    while True:
                        qmp_command('screendump', {'filename': str(capture)})
                        try:
                            check_color_bars(capture, args.x11_frame)
                            break
                        except RuntimeError:
                            if time.monotonic() >= scanout_deadline:
                                raise
                            time.sleep(0.05)
                    x11_captured = True
                    proc.stdin.write(b'\n'); proc.stdin.flush()
                if args.usb_input:
                    ready = b'USB_INPUT_READY' if input_phase == 0 else b'USB_INPUT_RELEASE_READY'
                    if input_phase < 2 and console_line(output, ready):
                        pressed = input_phase == 0
                        events = [
                            {'type': 'key', 'data': {'down': pressed,
                                'key': {'type': 'qcode', 'data': 'a'}}},
                            {'type': 'btn', 'data': {'down': pressed, 'button': 'left'}}]
                        if pressed:
                            events.append({'type': 'rel', 'data': {'axis': 'x', 'value': 12}})
                        qmp_command('input-send-event', {'events': events})
                        input_phase += 1
                if args.x11_input:
                    ready = (b'X11_INPUT_READY' if x11_input_phase == 0 else
                             b'X11_INPUT_RELEASE_READY')
                    if x11_input_phase < 2 and console_line(output, ready):
                        pressed = x11_input_phase == 0
                        events = [
                            {'type': 'key', 'data': {'down': pressed,
                                'key': {'type': 'qcode', 'data': 'a'}}},
                            {'type': 'btn', 'data': {'down': pressed, 'button': 'left'}}]
                        if pressed:
                            events.append({'type': 'rel', 'data': {'axis': 'x', 'value': 12}})
                        qmp_command('input-send-event', {'events': events})
                        x11_input_phase += 1
                if args.xenodm_login and not xenodm_login_sent and console_line(output, b'XENODM_LOGIN_READY'):
                    for field in ('qemudesktop', 'qemudesktoptest'):
                        for key in (*field, 'ret'):
                            qmp_command('send-key', {'keys': [{'type': 'qcode', 'data': key}], 'hold-time': 40})
                            time.sleep(0.08)
                        time.sleep(1)
                    xenodm_login_sent = True
                if answer is not None:
                    proc.stdin.write(answer); proc.stdin.flush()
            if proc.poll() is None and deadline is not None and time.monotonic() >= deadline:
                raise RuntimeError(f'guest run limit of {args.timeout}s expired; '
                                   'use --timeout 0 for a long native build')
            if proc.wait(timeout=5) != 0:
                raise RuntimeError('QEMU did not exit cleanly')
        for marker in (b'EFI_FFS_KERNEL:', b'\nINSTALLED_COMPILER_OK\r\n',
                       b'\nINSTALLED_RELEASE_OK\r\n', b'syncing disks... done', b'Attempting to power down...'):
            if marker not in output:
                raise RuntimeError('missing '+repr(marker))
        if b'\nINSTALLED_RELEASE_FAILED\r\n' in output:
            raise RuntimeError('installed checks failed')
        if b'reorder_kernel: failed' in output:
            raise RuntimeError('installed kernel relinking failed')
        if args.gpu_frame and (not gpu_captured or
                b'GPU_OK: wsdisplay identity, geometry, mmap and host-verified pixels' not in output):
            raise RuntimeError('installed framebuffer checks did not complete')
        if args.x11_frame and (not x11_captured or
                b'X11_DRAW_OK: 1280x800, four color bands, all server pixels verified' not in output):
            raise RuntimeError('Xorg server readback and host scanout checks did not complete')
        if args.usb_input and (input_phase != 2 or
                not console_line(output, b'USB_INPUT_OK: USB identity, key press/release, mouse motion/button')):
            raise RuntimeError('USB input checks did not complete')
        if args.x11_input and (x11_input_phase != 2 or
                not console_line(output, b'X11_INPUT_OK: key press/release, pointer motion and button press/release')):
            raise RuntimeError('Xorg input checks did not complete')
        if args.audio_wav and b'audio0 at azalia0' not in output:
            raise RuntimeError('HD Audio device did not attach')
        if update and b'\nINSTALLED_UPDATE_OK\r\n' not in output:
            raise RuntimeError('kernel update/relink did not complete')
        if args.require_pf and b'\nINSTALLED_PF_CARP_OK\r\n' not in output:
            raise RuntimeError('PF/CARP checks did not complete')
        if args.require_pf_traffic:
            if b'\nINSTALLED_PF_TRAFFIC_OK\r\n' not in output or requests != ['/pf-before', '/pf-after']:
                raise RuntimeError('PF traffic checks failed: ' + repr(requests))
        if args.require_nfs:
            for marker in (b'\nNFS_PROTOCOL_OK: v2-udp\r\n', b'\nNFS_PROTOCOL_OK: v3-udp\r\n',
                           b'\nNFS_PROTOCOL_OK: v3-tcp\r\n', b'\nINSTALLED_NFS_OK\r\n'):
                if marker not in output:
                    raise RuntimeError('missing NFS verification: ' + repr(marker))
        if args.xenodm_login and (not xenodm_login_sent or not console_line(output, b'XENODM_SESSION_OK')):
            raise RuntimeError('normal graphical login did not reach the default user session')
        if args.check_script and b'\nINSTALLED_EXTRA_CHECK_OK\r\n' not in output:
            raise RuntimeError('additional installed guest checks did not finish')
        if args.require_ksyms:
            for marker in (b'EFI_SYMBOLS_OK:', b'\nINSTALLED_KSYMS_OK\r\n'):
                if marker not in output:
                    raise RuntimeError('missing symbol verification: ' + repr(marker))
        print('INSTALLED_RELEASE_OK: EFI disk boot, multiuser login, network route and native compiler')
    finally:
        if server is not None:
            server.shutdown()
        if proc.poll() is None:
            proc.kill(); proc.wait()
