#!/usr/bin/env python3
"""Exercise DDB on a copied installed disk using KVM.

Direct boot has no loader-supplied ELF symbols, so breakpoint addresses come
from the exact kernel ELF. EFI mode also verifies loader-supplied symbols.
"""
import argparse
import fcntl
import os
from pathlib import Path
import re
import select
import shutil
import struct
import subprocess
import tempfile
import time

root=Path(__file__).resolve().parent.parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--kernel',type=Path,default=root/'build/kernel/DEBUGGER/bsd')
parser.add_argument('--disk',type=Path,required=True,help='installed root; copied before use')
parser.add_argument('--log-prefix',default='debugger-kvm')
parser.add_argument('--timeout',type=int,default=600)
parser.add_argument('--cpus',type=int,choices=(1,4),default=4)
parser.add_argument('--boot-config',action='store_true',help='also exercise -c and the boot configuration console')
parser.add_argument('--check-script',type=Path,help='extra guest shell checks after debugger/native checks, on the private disk copy')
parser.add_argument('--check-disk',type=Path,help='read-only virtio sd1 image for the extra guest checks')
parser.add_argument('--efi',action='store_true',help='boot installed DDB-enabled kernel through EFI and test symbolic commands')
parser.add_argument('--efi-loader',type=Path,default=root/'build/efi-loader/BOOTLOONGARCH64.EFI',
                    help='EFI loader artifact to validate, including a native-built loader')
args=parser.parse_args()
extra_script=args.check_script.read_text() if args.check_script else ''
if any(line in ('DDB_SCRIPT_END','DDB_EXTRA_END') for line in extra_script.splitlines()):
    parser.error('extra script contains a reserved heredoc delimiter')
if args.efi and not args.efi_loader.is_file():
    parser.error('EFI loader must exist')
if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*',args.log_prefix):
    parser.error('invalid log prefix')
if not args.kernel.is_file() or not args.disk.is_file():
    parser.error('kernel and installed disk must exist')
if args.check_disk and (not args.check_script or not args.check_disk.is_file() or args.check_disk.samefile(args.disk)):
    parser.error('--check-disk requires --check-script and a separate existing image')
with open('/dev/kvm','rb+') as device:
    if fcntl.ioctl(device,0xAE00,0)!=12:
        parser.error('unsupported KVM API')
symbols={}
for line in subprocess.check_output(['llvm-nm','--defined-only',str(args.kernel)],text=True).splitlines():
    fields=line.split()
    if len(fields)==3:
        symbols[fields[2]]=int(fields[0],16)
for name in ('main','loongarch_ddb_entry','kdb_trap','db_mp_enter'):
    if name not in symbols:
        parser.error(f'kernel lacks {name}')

with tempfile.TemporaryDirectory(prefix='ddb-disk-',dir=root/'build') as directory:
    disk=Path(directory)/'root.img'
    subprocess.run(['cp','--reflink=auto','--sparse=always','--',str(args.disk),str(disk)],check=True)
    command=['qemu-system-loongarch64','-machine','virt','-accel','kvm,kernel-irqchip=off',
             '-cpu','host','-smp',str(args.cpus),'-m','2048M','-nographic','-monitor','none',
             '-nic','none','-no-reboot',
             '-drive',f'file={disk},format=raw,if=none,id=root',
             '-device','virtio-blk-pci,drive=root,addr=2']
    if args.efi:
        variables=Path(directory)/'vars.fd'
        shutil.copyfile('/usr/share/qemu/edk2-loongarch64-vars.fd',variables)
        with disk.open('rb') as stream:
            stream.seek(512)
            header=stream.read(512)
            if header[:8]!=b'EFI PART':
                raise RuntimeError('installed disk lacks GPT')
            stream.seek(struct.unpack_from('<Q',header,72)[0]*512)
            entry=stream.read(128)
            offset=struct.unpack_from('<Q',entry,32)[0]*512
        for source,destination in (
            (root/'build'/('ddb-efi-bootconfig-launcher' if args.boot_config else 'ddb-efi-launcher')/'BOOTLOONGARCH64.EFI','BOOTLOONGARCH64.EFI'),
            (args.efi_loader,'LOADER.EFI')):
            subprocess.run(['mcopy','-o','-i',f'{disk}@@{offset}',
                            str(source),'::/EFI/BOOT/'+destination],check=True)
        command[-1]+=',bootindex=1'
        command+=['-drive','if=pflash,format=raw,readonly=on,file=/usr/share/qemu/edk2-loongarch64-code.fd',
                  '-drive',f'if=pflash,format=raw,file={variables}']
    else:
        command+=['-kernel',str(args.kernel.resolve()),'-append',
                  '-sdc' if args.boot_config else '-sd']
    if args.check_disk:
        command+=['-drive',f'file={args.check_disk.resolve()},format=raw,if=none,id=checks,readonly=on',
                  '-device','virtio-blk-pci,drive=checks,addr=3']
    process=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    transcript=bytearray()
    pending=bytearray()
    deadline=time.monotonic()+args.timeout
    with (root/'build'/f'{args.log_prefix}-test.log').open('wb',buffering=0) as log:
        def receive():
            if time.monotonic()>deadline:
                raise RuntimeError('debugger test timed out')
            if not select.select([process.stdout],[],[],0.2)[0]:
                if process.poll() is not None:
                    raise RuntimeError('QEMU exited before the expected prompt')
                return
            data=os.read(process.stdout.fileno(),65536)
            if not data:
                raise RuntimeError('QEMU closed its console before the expected prompt')
            log.write(data); transcript.extend(data); pending.extend(data)
            if b'panic:' in pending or re.search(rb'(?:^|[\r\n])DDB_TEST_FAILED[\r\n]',pending):
                raise RuntimeError('guest reported failure')

        def expect(pattern):
            while True:
                match=re.search(pattern,pending)
                if match:
                    response=bytes(pending[:match.end()]); del pending[:match.end()]
                    return response
                receive()

        def send(command):
            process.stdin.write(command.encode()+b'\n'); process.stdin.flush()

        def ddb(command,required=None):
            send(command)
            response=expect(rb'ddb(?:\{[0-9]+\})?> $').replace(b'\r', b'')
            if required is not None and not re.search(required,response):
                raise RuntimeError(f'missing result for DDB command: {command}')
            for failure in (b'No such command',b'Symbol not found',b'No symbol table',b'Syntax error'):
                if failure in response:
                    raise RuntimeError(f'DDB command failed: {command}')
            return response

        def registers():
            result=ddb('show registers',rb'(?m)^r31\s+')
            found={name.decode():int(value,16) for name,value in
                   re.findall(rb'(?m)^(pc|ra)\s+(?:0x)?([0-9a-f]+)',result)}
            if set(found)!= {'pc','ra'}:
                raise RuntimeError('missing program counter or return address')
            return found

        def step_return():
            state=registers()
            if state['pc']!=symbols['loongarch_ddb_entry']+4:
                raise RuntimeError('explicit entry did not skip its break instruction')
            # ld ra; ld fp; add sp; ret: three sequential successors then JIRL.
            for _ in range(3):
                ddb('step',rb'Stopped at')
                after=registers()
                if after['pc']!=state['pc']+4:
                    raise RuntimeError('incorrect sequential single step')
                state=after
            ddb('step',rb'Stopped at')
            if registers()['pc']!=state['ra']:
                raise RuntimeError('incorrect indirect-return single step')

        try:
            expect(rb'ddb(?:\{[0-9]+\})?> $')
            if args.efi:
                for marker in (b'EFI_DDB_LAUNCH: -sdc' if args.boot_config else b'EFI_DDB_LAUNCH: -sd',b'EFI_FFS_KERNEL:',
                               b'EFI_SYMBOLS_OK:',b'bytes of bsd ELF symbol table'):
                    if marker not in transcript:
                        raise RuntimeError(f'missing EFI evidence: {marker!r}')
            ddb('set $lines = 0')
            early_trace=ddb('trace,4',rb'loongarch_ddb_entry' if args.efi else rb'ffff[0-9a-f]+')
            if args.efi and (b'initloongarch' not in early_trace or b'.L0' in early_trace):
                raise RuntimeError('EFI entry trace lacks readable C caller')
            ddb('x/x 0xffff900000000000',rb'DDB: unreadable RAM range')
            step_return()
            ddb('break main' if args.efi else f'break 0x{symbols["main"]:x}')
            ddb('continue',rb'Breakpoint at')
            if registers()['pc']!=symbols['main']:
                raise RuntimeError('breakpoint stopped at the wrong address')
            ddb(f'delete 0x{symbols["main"]:x}')
            ddb('step',rb'Stopped at')
            if registers()['pc']!=symbols['main']+4:
                raise RuntimeError('breakpoint step-over failed')
            send('continue')
            if args.boot_config:
                expect(rb'UKC> $')
                send('find lsrtc0')
                result=expect(rb'UKC> $')
                if not re.search(rb'lsrtc0 at mainbus',result):
                    raise RuntimeError('boot configuration did not find the RTC')
                # Reversible configuration edits, restored before attachment.
                for action in ('disable','enable'):
                    send(action+' lsrtc0')
                    result=expect(rb'UKC> $')
                    if (action+'d').encode() not in result:
                        raise RuntimeError('boot configuration edit was not acknowledged')
                send('ddb')
                expect(rb'ddb(?:\{[0-9]+\})?> $')
                ddb('set $lines = 0')
                step_return()
                send('continue')
                expect(rb'UKC> $')
                send('quit')
            # GPT/OpenBSD-label root selection may be automatic or prompted.
            while not re.search(rb'(?:^|[\r\n])# $',pending):
                if re.search(rb'root device[^\r\n]*: $',pending):
                    pending.clear(); send('sd0a')
                elif re.search(rb'swap device[^\r\n]*: $',pending):
                    pending.clear(); send('')
                elif re.search(rb'file system[^\r\n]*: $',pending):
                    pending.clear(); send('ffs')
                elif re.search(rb'Enter pathname of shell or RETURN for sh: $',pending):
                    pending.clear(); send('')
                receive()
            expect(rb'(?:^|[\r\n])# $')
            send("mount -u -w / && mount -a && stty -echo && printf 'DDB_FS_READY\\n'")
            expect(rb'(?:^|[\r\n])DDB_FS_READY\r?\n')
            expect(rb'(?:^|[\r\n])# $')
            script=r'''set -e
test "$(/sbin/sysctl -n hw.ncpuonline)" = @CPUS@
test "$(uname -m)" = loongarch64
/sbin/sysctl ddb.console=1
for round in 1 2 3; do
    /sbin/sysctl ddb.trigger=1
    printf 'DDB_RESUMED_%s\n' "$round"
done
printf '#include <stdio.h>\n#include <unistd.h>\nint main(void) { if (getpid() <= 1) return 1; puts("DDB_NATIVE_OK"); return 0; }\n' > /home/ddb-check.c
cc -Wall -Wextra -Werror /home/ddb-check.c -o /home/ddb-check
/home/ddb-check
rm /home/ddb-check /home/ddb-check.c
@EXTRA_CHECK@
printf 'DDB_GUEST_OK\n'
/sbin/halt -p
'''
            script=script.replace('@CPUS@',str(args.cpus))
            extra=("cat > /tmp/ddb-extra.sh <<'DDB_EXTRA_END'\n"+
                   extra_script+"\nDDB_EXTRA_END\n/bin/sh /tmp/ddb-extra.sh") if args.check_script else ''
            script=script.replace('@EXTRA_CHECK@',extra)
            # Avoid mistaking the script's echoed text for a guest result.
            send("cat > /tmp/ddb-check.sh <<'DDB_SCRIPT_END'\n"+script+"DDB_SCRIPT_END")
            expect(rb'(?:^|[\r\n])# $')
            send('/bin/sh /tmp/ddb-check.sh || echo DDB_TEST_FAILED')
            for round_number in range(1,4):
                expect(rb'ddb(?:\{[0-9]+\})?> $')
                ddb('set $lines = 0')
                late_trace=ddb('trace,4',rb'loongarch_ddb_entry' if args.efi else rb'ffff[0-9a-f]+')
                if args.efi and (b'ddb_sysctl' not in late_trace or b'.L0' in late_trace):
                    raise RuntimeError('EFI triggered trace lacks readable C caller')
                ddb('x/x 0xffff900000000000',rb'DDB: unreadable RAM range')
                step_return()
                send('continue')
                expect(f'DDB_RESUMED_{round_number}\r?\n'.encode())
            expect(rb'DDB_NATIVE_OK\r?\n')
            expect(rb'DDB_GUEST_OK\r?\n')
            expect(rb'syncing disks\.\.\. done')
            expect(rb'Attempting to power down')
            if process.wait(timeout=30)!=0:
                raise RuntimeError('QEMU exited unsuccessfully')
        finally:
            if process.poll() is None:
                process.terminate()
                try: process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill(); process.wait()
print(f'PASS: DDB entry, memory recovery, stepping, breakpoint, {args.cpus}-CPU resumes and native work')
