#!/usr/bin/env python3
"""Export a completed native release or expanded-driver kernel and its matching relink objects."""
import argparse
import hashlib
import io
from pathlib import Path
import re
import struct
import subprocess
import tarfile

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--config', choices=('GENERIC', 'GENERIC.MP', 'DRIVERS', 'DRIVERS.GPU', 'SERVICES', 'DEBUGGER'), default='GENERIC')
parser.add_argument('--image', type=Path, required=True)
parser.add_argument('--build-log', type=Path, required=True)
parser.add_argument('--output', type=Path, help='export directory; defaults to build/<configuration>-export')
parser.add_argument('--profile', action='store_true', help='export the separately built profiling configuration')
args = parser.parse_args()
if args.profile:
    args.config += '.PROF'
if args.output is None:
    args.output = root/'build'/(args.config.lower().replace('.', '-')+'-export')
log = args.build_log.read_bytes()
config_marker = ('NATIVE_KERNEL_CONFIG_OK: '+args.config).encode()
if config_marker not in log.replace(b'\r', b'').splitlines():
    parser.error('missing exact kernel configuration marker')
for marker in (b'NATIVE_KERNEL_BUILD_OK:',
               b'syncing disks... done', b'Attempting to power down...'):
    if marker not in log:
        parser.error('incomplete kernel log: '+marker.decode())
if b'NATIVE_KERNEL_BUILD_FAILED:' in log or b'panic:' in log:
    parser.error('kernel build log contains a failure')

def read(path):
    return subprocess.check_output([str(root/'build/host/ffs-cat'), str(args.image), path])

kernel = read('/bsd.'+args.config.lower()+'.native')
if kernel[:7] != b'\x7fELF\x02\x01\x01' or struct.unpack_from('<HH', kernel, 16) != (2, 258):
    raise SystemExit('kernel is not a LoongArch ELF executable')
objdir = '/usr/obj/release-kernel/'+args.config+'/'
objects = read(objdir+'lorder').decode().split()
if not objects or len(objects) != len(set(objects)) or any(not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_-]*\.o', name) for name in objects):
    raise SystemExit('invalid kernel link order')
objects += ['gap.o', 'gapdummy.o', 'swapgeneric.o']
args.output.mkdir(parents=True, exist_ok=True)
archive = args.output/'kernel.tgz.tmp'
with tarfile.open(archive, 'w:gz') as tar:
    for name in ['Makefile', 'ld.script', 'makegap.sh', *objects]:
        data = read(objdir+name)
        member = tarfile.TarInfo(args.config+'/'+name)
        member.size = len(data)
        member.mode = 0o644
        member.uname, member.gname = 'root', 'wheel'
        tar.addfile(member, io.BytesIO(data))
(args.output/'bsd.tmp').write_bytes(kernel)
(args.output/'bsd.tmp').replace(args.output/'bsd')
archive.replace(args.output/'kernel.tgz')
with (args.output/'SHA256').open('w') as stream:
    for name in ('bsd', 'kernel.tgz'):
        digest = hashlib.sha256((args.output/name).read_bytes()).hexdigest()
        stream.write(f'SHA256 ({name}) = {digest}\n')
print('GENERIC_EXPORT_OK:', args.config, args.output, 'matching relink objects:', len(objects))
