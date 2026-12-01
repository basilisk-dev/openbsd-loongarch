#!/usr/bin/env python3
"""Cross-build release libcrypto with the LoongArch architecture overlay."""
import concurrent.futures
import os
from pathlib import Path
import re
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
os.chdir(root)
out = root/'build/libcrypto'
out.mkdir(exist_ok=True)
source = out/'src'
if source.exists():
    shutil.rmtree(source)
shutil.copytree(root/'upstream/openbsd-8.0/lib/libcrypto', source,
    ignore=shutil.ignore_patterns('CVS'))
shutil.copytree(root/'port/lib/libcrypto', source, dirs_exist_ok=True)
body = (source/'Makefile').read_text()
body = body.replace('.include <bsd.lib.mk>', '').replace('.include <bsd.subdir.mk>', '')
(source/'Selected.mk').write_text('MACHINE=loongarch64\nMACHINE_ARCH=loongarch64\nMACHINE_CPU=loongarch64\nCOMPILER_VERSION=clang\nNOMAN=yes\n'+body+'\nSELECTED:=${SRCS}\nFLAGS:=${CFLAGS}\nHEADERS:=${HDRS}\n')
make = [str(root/'build/host/make/make'), '-r', '-m',
    str(root/'upstream/openbsd-8.0/share/mk'), '-f', 'Selected.mk']
def query(variable):
    return subprocess.check_output(make+['-V', variable], cwd=source, text=True).split()
names = query('SELECTED')
flags = query('FLAGS')
path_line = re.search(r'^\.PATH:\s*(.*)$', body.replace('\\\n', ' '), re.M).group(1)
paths = [source] + [Path(p.replace('${LCRYPTO_SRC}', str(source)).replace('${MACHINE_CPU}', 'loongarch64'))
    for p in path_line.split()]
subprocess.run(make+['obj_mac.h', 'obj_dat.h'], cwd=source, check=True)
include = out/'include/openssl'
include.mkdir(parents=True, exist_ok=True)
for path in query('HEADERS')+[str(source/'obj_mac.h')]:
    shutil.copy2(path, include/Path(path).name)
flags = [os.environ.get('CLANG', 'clang'), '--target=loongarch64-unknown-openbsd8.0',
    '-march=loongarch64', '-mabi=lp64d', '-mno-relax', '-fPIC', '-DPIC',
    '-fno-emulated-tls', '-ftls-model=initial-exec', '-O2', '-gdwarf-4',
    # The release Clang leaves pointer-sign diagnostics disabled by default.
    '-nostdinc', *flags, '-Wno-pointer-sign', '-I'+str(out/'include'), '-I'+str(root/'build/user-sysroot/usr/include')]
def compile(name):
    matches = [p/name for p in paths if (p/name).is_file()]
    if not matches:
        raise RuntimeError(f'missing source {name}')
    obj = out/(Path(name).stem+'.o')
    result = subprocess.run(flags+['-c', str(matches[0]), '-o', str(obj)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return obj, result.returncode, result.stdout
if len({Path(name).stem for name in names}) != len(names):
    raise SystemExit('duplicate object names')
with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
    results = list(pool.map(compile, names))
(out/'build.log').write_text(''.join(log for _,_,log in results))
if any(code for _,code,_ in results):
    raise SystemExit(f'libcrypto compilation failed: {out}/build.log')
objects = [str(obj) for obj,_,_ in results]
archive = out/'libcrypto.a.tmp'
archive.unlink(missing_ok=True)
subprocess.run(['llvm-ar', 'rcsD', str(archive), *objects], check=True)
archive.replace(out/'libcrypto.a')
subprocess.run(make+['Symbols.map'], cwd=source, check=True)
version = dict(re.findall(r'^(major|minor)=(\d+)', (source/'shlib_version').read_text(), re.M))
soname = 'libcrypto.so.'+version['major']+'.'+version['minor']
libc = list((root/'build/libc-pic').glob('libc.so.*'))
if len(libc) != 1:
    raise SystemExit('expected exactly one shared libc')
subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch',
    '--no-relax', '--shared', '--no-undefined', '-soname', soname,
    '--version-script='+str(source/'Symbols.map'), '-T', 'bootstrap/user/shared.ld',
    'build/csu/crtbeginS.o', *objects, str(libc[0]),
    'build/compiler-rt/libcompiler_rt.a', 'build/csu/crtendS.o',
    '-o', str(out/soname)], check=True)
subprocess.run(['python3', 'tools/check-elf-layout.py', str(out/soname)], check=True)
print(f'libcrypto: {len(names)} objects, static archive and {soname}')
