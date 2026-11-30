#!/usr/bin/env python3
"""Cross-build the release curses library, retaining its source generators."""
import os
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
subprocess.run(['python3', 'tools/build-user-headers.py'], check=True)
source = root/'upstream/openbsd-8.0/lib/libcurses'
out = root/'build/curses'
out.mkdir(exist_ok=True)
cc = os.environ.get('CLANG', 'clang')
flags = '--target=loongarch64-unknown-openbsd -march=loongarch64 -mabi=lp64d -mno-relax -fno-pic -fno-pie -fno-emulated-tls -fno-stack-protector -ffreestanding -O2 -gdwarf-4 -nostdinc -I'+str(root/'build/user-sysroot/usr/include')
# Only build-system plumbing changes; all target and generator sources remain
# pristine. .CURDIR is redirected because this is an out-of-tree host build.
body = (source/'Makefile').read_text().replace('${.CURDIR}', str(source))
body = body.replace('.include <bsd.lib.mk>', '')
makefile = f'''all:
MACHINE=loongarch64
MACHINE_ARCH=loongarch64
COMPILER_VERSION=clang
CC={cc} {flags}
HOSTCC=cc
HOSTCFLAGS=-O2 -D_DEFAULT_SOURCE -D_XOPEN_SOURCE=700
HOSTLDFLAGS=
CFLAGS=
CPPFLAGS=-I. -I{source}
'''+body+'''
.SUFFIXES: .c .o
.c.o:
	${CC} ${CFLAGS} ${CPPFLAGS} -MD -MF ${.TARGET:R}.d -c ${.IMPSRC} -o ${.TARGET}
OBJECTS:=${SRCS:R:S/$/.o/}
all: ${OBJECTS}
${OBJECTS}: ${GENERATED} Makefile
${GENERATED}: Makefile
.for object in ${OBJECTS}
.if exists(${object:R}.d)
.include "${object:R}.d"
.endif
.endfor
RESOLVED_OBJECTS:=${OBJECTS}
'''
if not (out/'Makefile').exists() or (out/'Makefile').read_text() != makefile:
    (out/'Makefile').write_text(makefile)
cmd = [str(root/'build/host/make/make'), '-r', '-m', str(root/'upstream/openbsd-8.0/share/mk')]
with (out/'build.log').open('w') as log:
    result = subprocess.run(cmd+['-k','-j16','all'], cwd=out, stdout=log, stderr=subprocess.STDOUT)
if result.returncode:
    raise SystemExit('curses build failed; see build/curses/build.log')
objects = subprocess.check_output(cmd+['-V','RESOLVED_OBJECTS'],cwd=out,text=True).split()
archive = out/'libcurses.a.tmp'
archive.unlink(missing_ok=True)
subprocess.run([os.environ.get('LLVM_AR','llvm-ar'), 'rcsD', str(archive),
    *[str(out/name) for name in objects]], check=True)
archive.replace(out/'libcurses.a')
print(f'{len(objects)} curses objects: {out}/libcurses.a')
