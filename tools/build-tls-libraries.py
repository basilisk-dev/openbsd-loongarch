#!/usr/bin/env python3
"""Cross-build release libssl and libtls against the ported libcrypto."""
import concurrent.futures
import os
from pathlib import Path
import re
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/tls-sources'
stage.mkdir(exist_ok=True)
crypto_link = stage/'libcrypto'
if not crypto_link.exists():
    crypto_link.symlink_to(root/'build/libcrypto/src', target_is_directory=True)
include = root/'build/tls-include'
include.mkdir(exist_ok=True)
shutil.copytree(root/'build/libcrypto/include', include, dirs_exist_ok=True)
def shared(directory, pattern):
    matches = list((root/'build'/directory).glob(pattern))
    if len(matches) != 1:
        raise SystemExit(f'expected exactly one {directory}/{pattern}')
    return str(matches[0])
for name in ('ssl', 'tls'):
    source = stage/('lib'+name)
    if source.exists():
        shutil.rmtree(source)
    shutil.copytree(root/'upstream/openbsd-8.0/lib'/('lib'+name), source,
        ignore=shutil.ignore_patterns('CVS'))
    out = root/'build'/('lib'+name)
    out.mkdir(exist_ok=True)
    body = (source/'Makefile').read_text().replace('.include <bsd.lib.mk>', '').replace('.include <bsd.subdir.mk>', '')
    (source/'Selected.mk').write_text('MACHINE=loongarch64\nMACHINE_ARCH=loongarch64\nMACHINE_CPU=loongarch64\nCOMPILER_VERSION=clang\nNOMAN=yes\n'+body+'\nSELECTED:=${SRCS}\nFLAGS:=${CFLAGS}\nHEADERS:=${HDRS}\n')
    make = [str(root/'build/host/make/make'), '-r', '-m',
        str(root/'upstream/openbsd-8.0/share/mk'), '-f', 'Selected.mk']
    def query(variable):
        return subprocess.check_output(make+['-V', variable], cwd=source, text=True).split()
    names = query('SELECTED')
    for header in query('HEADERS'):
        target = include/('openssl' if name == 'ssl' else '')/Path(header).name
        shutil.copy2(source/header, target)
    flags = [os.environ.get('CLANG', 'clang'), '--target=loongarch64-unknown-openbsd8.0',
        '-march=loongarch64', '-mabi=lp64d', '-mno-relax', '-fPIC', '-DPIC',
        '-fno-emulated-tls', '-ftls-model=initial-exec', '-O2', '-gdwarf-4',
        '-nostdinc', *query('FLAGS'), '-Wno-pointer-sign', '-I'+str(include),
        '-I'+str(root/'build/user-sysroot/usr/include')]
    def compile(filename):
        obj = out/(Path(filename).stem+'.o')
        result = subprocess.run(flags+['-c', str(source/filename), '-o', str(obj)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        return obj, result.returncode, result.stdout
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(compile, names))
    (out/'build.log').write_text(''.join(log for _,_,log in results))
    if any(code for _,code,_ in results):
        raise SystemExit(f'lib{name} compile failed: {out}/build.log')
    objects = [str(obj) for obj,_,_ in results]
    archive = out/('lib'+name+'.a.tmp')
    archive.unlink(missing_ok=True)
    subprocess.run(['llvm-ar', 'rcsD', str(archive), *objects], check=True)
    archive.replace(out/('lib'+name+'.a'))
    subprocess.run(make+['Symbols.map'], cwd=source, check=True)
    version = dict(re.findall(r'^(major|minor)=(\d+)', (source/'shlib_version').read_text(), re.M))
    soname = 'lib'+name+'.so.'+version['major']+'.'+version['minor']
    dependencies = [shared('libcrypto', 'libcrypto.so.*'), shared('libc-pic', 'libc.so.*')]
    if name == 'tls':
        dependencies.insert(0, shared('libssl', 'libssl.so.*'))
    subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch',
        '--no-relax', '--shared', '--no-undefined', '-soname', soname,
        '--version-script='+str(source/'Symbols.map'), '-T', 'bootstrap/user/shared.ld',
        'build/csu/crtbeginS.o', *objects, *dependencies, 'build/compiler-rt/libcompiler_rt.a',
        'build/csu/crtendS.o', '-o', str(out/soname)], check=True)
    subprocess.run(['python3', 'tools/check-elf-layout.py', str(out/soname)], check=True)
    print(f'lib{name}: {len(names)} objects, archive and {soname}')
