#!/usr/bin/env python3
"""Build the release futex-based pthread library as a target shared object."""
import argparse
import concurrent.futures
import os
from pathlib import Path
import re
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
subprocess.run(['python3', 'tools/build-user-headers.py'], check=True)
source = root/'upstream/openbsd-8.0/lib/librthread'
libc = root/'upstream/openbsd-8.0/lib/libc'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--static', action='store_true', help='build the native static archive')
args = parser.parse_args()
out = root/('build/pthread-static' if args.static else 'build/pthread')
out.mkdir(exist_ok=True)
body = (source/'Makefile').read_text().split('\nSRCDIR=')[0]
(out/'Makefile').write_text('MACHINE_ARCH=loongarch64\nMACHINE_CPU=loongarch64\n'+body+'\nSELECTED:=${SRCS}\n')
names = subprocess.check_output([str(root/'build/host/make/make'), '-r', '-f',
    str(out/'Makefile'), '-V', 'SELECTED'], cwd=source, text=True).split()
flags = [os.environ.get('CLANG','clang'), '--target=loongarch64-unknown-openbsd',
    '-march=loongarch64','-mabi=lp64d','-mno-relax','-fPIC','-DPIC','-DFUTEX',
    '-fno-emulated-tls','-ftls-model=initial-exec','-ffreestanding','-fno-stack-protector',
    '-O2','-gdwarf-4','-nostdinc','-I'+str(source),'-include','namespace.h',
    '-I'+str(root/'port/lib/libc/arch/loongarch64'),'-I'+str(libc/'include'),
    '-Ibuild/user-sysroot/usr/include']
if args.static:
    flags = [flag for flag in flags if flag not in ('-fPIC', '-DPIC', '-ftls-model=initial-exec')]
    flags += ['-fno-pic', '-fno-pie']
def compile(name):
    obj = out/(Path(name).stem+'.o')
    result = subprocess.run(flags+['-c',str(source/name),'-o',str(obj)],
        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    return obj,result.returncode,result.stdout
with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
    results = list(pool.map(compile,names))
(out/'build.log').write_text(''.join(log for _,_,log in results))
if any(code for _,code,_ in results):
    raise SystemExit('pthread compile failed; see build/pthread/build.log')
if args.static:
    archive = out/'libpthread.a.tmp'
    archive.unlink(missing_ok=True)
    subprocess.run(['llvm-ar', 'rcsD', str(archive), *[str(obj) for obj,_,_ in results]], check=True)
    archive.replace(out/'libpthread.a')
    print(f'{len(names)} static pthread objects: {out}/libpthread.a')
    raise SystemExit(0)
versions = []
for directory, name in ((libc,'libc'),(source,'libpthread')):
    v = dict(re.findall(r'^(major|minor)=(\d+)', (directory/'shlib_version').read_text(), re.M))
    versions.append(name+'.so.'+v['major']+'.'+v['minor'])
cmd = [os.environ.get('LD_LLD','ld.lld'),'-m','elf64loongarch','--no-relax',
    '--shared','--no-undefined','-z','nodelete','-soname',versions[1],
    '--version-script='+str(source/'Symbols.map'),'-T','bootstrap/user/shared.ld',
    *[str(obj) for obj,_,_ in results],str(root/'build/libc-pic'/versions[0]),
    'build/compiler-rt/libcompiler_rt.a','-o',str(out/versions[1])]
result = subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
with (out/'build.log').open('a') as log:
    log.write(result.stdout)
if result.returncode:
    raise SystemExit('pthread link failed; see build/pthread/build.log')
subprocess.run(['python3','tools/check-elf-layout.py',str(out/versions[1])],check=True)
print(f'{len(names)} pthread objects: {out/versions[1]}')
