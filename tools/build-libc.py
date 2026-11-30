#!/usr/bin/env python3
"""Cross-build release libc objects; fail if any selected routine is missing."""
import os
import argparse
from pathlib import Path
import subprocess
import struct
parser = argparse.ArgumentParser(description=__doc__)
models = parser.add_mutually_exclusive_group()
models.add_argument('--pic', action='store_true')
models.add_argument('--pie', action='store_true', help='build static libc for position-independent executables')
args = parser.parse_args()
root = Path(__file__).resolve().parent.parent
src = root / 'upstream/openbsd-8.0/lib/libc'
port = root / 'port/lib/libc/arch/loongarch64'
overlay = root / 'build/user-src/libc'
overlay.mkdir(parents=True, exist_ok=True)
for entry in src.iterdir():
    if entry.name in ('CVS', 'arch'):
        continue
    dest = overlay / entry.name
    if not dest.exists():
        dest.symlink_to(entry)
arch = overlay / 'arch'
arch.mkdir(exist_ok=True)
for entry in (src/'arch').iterdir():
    if entry.name == 'CVS':
        continue
    dest = arch / entry.name
    if not dest.exists():
        dest.symlink_to(entry)
if not (arch/'loongarch64').exists():
    (arch/'loongarch64').symlink_to(port)
subprocess.run(['python3', str(root/'tools/build-user-headers.py')], check=True)
variant = 'libc-pic' if args.pic else 'libc-pie' if args.pie else 'libc'
out = root/'build'/variant
out.mkdir(exist_ok=True)
flags = '--target=loongarch64-unknown-openbsd -march=loongarch64 -mabi=lp64d -mno-relax -fno-pic -fno-pie -fno-stack-protector -ffreestanding -O2 -gdwarf-4'
if args.pie:
    flags = flags.replace('-fno-pic -fno-pie', '-fPIE -fno-emulated-tls')
if args.pic:
    flags = flags.replace('-fno-pic -fno-pie', '-fPIC -DPIC -fno-emulated-tls -ftls-model=initial-exec')
makefile = f'''all:
MACHINE=loongarch64
MACHINE_ARCH=loongarch64
MACHINE_CPU=loongarch64
COMPILER_VERSION=clang
LIBCSRCDIR={overlay}
DESTDIR={root}/build/user-sysroot
CC={os.environ.get('CLANG', 'clang')}
LD={os.environ.get('LD_LLD', 'ld.lld')}
CFLAGS={flags} -nostdinc -idirafter ${{DESTDIR}}/usr/include -I${{LIBCSRCDIR}} -I{src}
DFLAGS=-MD
COMPILE.S=${{CC}} {flags} -c
.include <bsd.own.mk>
.include "${{LIBCSRCDIR}}/Makefile.inc"
.SUFFIXES: .c .S .o
.c.o:
\t${{CC}} ${{CFLAGS}} -MD -MF ${{.TARGET:R}}.d -c ${{.IMPSRC}} -o ${{.TARGET}}
.S.o:
\t${{COMPILE.S}} ${{AINC}} -MD -MF ${{.TARGET:R}}.d -c ${{.IMPSRC}} -o ${{.TARGET}}
ALL_OBJECTS:=${{SRCS:R:S/$/.o/:N.o}} ${{OBJS}}
all: ${{ALL_OBJECTS}}
${{ALL_OBJECTS}}: Makefile
.for object in ${{ALL_OBJECTS}}
.if exists(${{object:R}}.d)
.include "${{object:R}}.d"
.endif
.endfor
RESOLVED_SRCS:=${{SRCS}}
RESOLVED_OBJECTS:=${{ALL_OBJECTS}}
'''
if not (out/'Makefile').exists() or (out/'Makefile').read_text() != makefile:
    (out/'Makefile').write_text(makefile)
cmd = [str(root/'build/host/make/make'), '-r', '-m', str(root/'upstream/openbsd-8.0/share/mk')]
for variable in ['SRCS','OBJECTS']:
    with (out/(variable.lower()+'.txt')).open('w') as stream:
        subprocess.run(cmd+['-V','RESOLVED_'+variable],cwd=out,check=True,stdout=stream)
logpath = root/'build'/(variant+'-build.log')
with logpath.open('w') as log:
    result = subprocess.run(cmd+['-k','-j',str(min(os.cpu_count() or 1,16)),'all'],cwd=out,stdout=log,stderr=subprocess.STDOUT)
selected = set((out/'objects.txt').read_text().split())
missing = sorted(name for name in selected if not (out/name).exists())
for name in selected - set(missing):
    data = (out/name).read_bytes()
    if data[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<HH', data, 16) != (1, 258):
        raise SystemExit(f'Invalid target object: {name}')
(out/'missing-objects.txt').write_text('\n'.join(missing)+'\n')
print(f'{len(selected) - len(missing)}/{len(selected)} selected objects exist; {len(missing)} missing')
print(f'libc build exit {result.returncode}; see {logpath}')
if result.returncode == 0 and not missing:
    # Recreate, rather than update, so removed source selections cannot leave
    # stale archive members. Publish only after ar succeeds.
    archive = out / 'libc.a.tmp'
    archive.unlink(missing_ok=True)
    subprocess.run([os.environ.get('LLVM_AR', 'llvm-ar'), 'rcsD', str(archive),
                    *[str(out/name) for name in sorted(selected)]], check=True)
    archive.replace(out / 'libc.a')
    print(out / 'libc.a')
raise SystemExit(result.returncode)
