#!/usr/bin/env python3
"""Build and stage a native dynamic test in the release-init image."""
import os
import argparse
import re
import shutil
from pathlib import Path
import subprocess
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--pie', action='store_true')
args = parser.parse_args()
root = Path(__file__).resolve().parent.parent
os.chdir(root)
prefix = 'pie' if args.pie else 'dynamic'
out = root / ('build/'+prefix+'-check')
model = ['-fPIE', '-DPIE_CHECK'] if args.pie else ['-fno-pic', '-fno-pie']
link_model = ['-pie', '--defsym=PIE_BASE=0'] if args.pie else []
crt0 = 'build/csu/Scrt0.o' if args.pie else 'build/csu/crt0.o'
begin = 'build/csu/crtbeginP.o' if args.pie else 'build/csu/crtbegin.o'
end = 'build/csu/crtendP.o' if args.pie else 'build/csu/crtend.o'
out.mkdir(exist_ok=True)
version = dict(re.findall(r'^(major|minor)=(\d+)',
    (root/'upstream/openbsd-8.0/lib/libc/shlib_version').read_text(), re.M))
soname = 'libc.so.'+version['major']+'.'+version['minor']
shared_libc = root/'build/libc-pic'/soname
subprocess.run([os.environ.get('CLANG', 'clang'), '--target=loongarch64-unknown-openbsd',
    '-march=loongarch64', '-mabi=lp64d', '-mno-relax', *model,
    '-fno-emulated-tls', '-ffreestanding', '-fno-stack-protector', '-O2', '-gdwarf-4', '-nostdinc',
    '-Ibuild/user-sysroot/usr/include', '-c', 'bootstrap/user/dynamic-check.c',
    '-o', str(out/'main.o')], check=True)
subprocess.run([os.environ.get('CLANG', 'clang'), '--target=loongarch64-unknown-openbsd',
    '-march=loongarch64', '-mabi=lp64d', '-mno-relax', '-fPIC', '-fno-emulated-tls',
    '-ftls-model=initial-exec', '-ffreestanding', '-fno-stack-protector', '-O2',
    '-c', 'bootstrap/user/dynamic-lib.c', '-o', str(out/'shared.o')], check=True)
subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch',
    '--no-relax', '--shared', '-soname', 'libport.so.1.0', str(out/'shared.o'),
    '-o', str(out/'libport.so.1.0')], check=True)
subprocess.run([os.environ.get('CLANG', 'clang'), '--target=loongarch64-unknown-openbsd',
    '-march=loongarch64', '-mabi=lp64d', '-mno-relax', '-fPIC', '-fno-emulated-tls',
    '-ffreestanding', '-fno-stack-protector', '-O2', '-c',
    'bootstrap/user/dynamic-late.c', '-o', str(out/'late.o')], check=True)
subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch',
    '--no-relax', '--shared', '-soname', 'liblate.so.1.0', str(out/'late.o'),
    '-o', str(out/'liblate.so.1.0')], check=True)
subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch',
    '--no-relax', *link_model, '-T', 'bootstrap/user/dynamic.ld', '--dynamic-linker', '/usr/libexec/ld.so',
    '-rpath', '/usr/lib', '--export-dynamic', crt0,
    begin, str(out/'main.o'), str(out/'libport.so.1.0'), str(shared_libc), 'build/compiler-rt/libcompiler_rt.a',
    end, '-o', str(out/'dynamic-check')], check=True)
print(out/'dynamic-check')

stage = root/('build/'+prefix+'-test-root')
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/init-test-root', stage, symlinks=True)
shutil.copy2(out/'dynamic-check', stage/'bin/dynamic-check')
(stage/'usr/libexec').mkdir(parents=True, exist_ok=True)
(stage/'usr/lib').mkdir(parents=True, exist_ok=True)
shutil.copy2(root/'build/ldso/ld.so', stage/'usr/libexec/ld.so')
shutil.copy2(out/'libport.so.1.0', stage/'usr/lib/libport.so.1.0')
shutil.copy2(shared_libc, stage/'usr/lib'/soname)
shutil.copy2(out/'liblate.so.1.0', stage/'usr/lib/liblate.so.1.0')
(stage/'dynamic/bin').mkdir(parents=True, exist_ok=True)
for name in ('echo', 'cat', 'pwd', 'printf'):
    obj = root/'build/base-programs'/name/(name+'.o')
    if args.pie:
        srcdir = 'usr.bin' if name == 'printf' else 'bin'
        obj = out/(name+'.o')
        subprocess.run([os.environ.get('CLANG', 'clang'), '--target=loongarch64-unknown-openbsd',
            '-march=loongarch64', '-mabi=lp64d', '-mno-relax', '-fPIE', '-fno-emulated-tls',
            '-ffreestanding', '-fno-stack-protector', '-O2', '-nostdinc',
            '-Ibuild/user-sysroot/usr/include', '-c',
            str(root/'upstream/openbsd-8.0'/srcdir/name/(name+'.c')), '-o', str(obj)], check=True)
    subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch',
        '--no-relax', *link_model, '-T', 'bootstrap/user/dynamic.ld', '--dynamic-linker', '/usr/libexec/ld.so',
        '-rpath', '/usr/lib', crt0, begin,
        str(obj), str(shared_libc),
        'build/compiler-rt/libcompiler_rt.a', end,
        '-o', str(stage/'dynamic/bin'/name)], check=True)
subprocess.run([os.environ.get('CLANG', 'clang'), '--target=loongarch64-unknown-openbsd',
    '-march=loongarch64', '-mabi=lp64d', '-mno-relax', *model, '-fno-emulated-tls',
    '-ffreestanding', '-fno-stack-protector', '-O2', '-nostdinc',
    '-Ibuild/user-sysroot/usr/include', '-c', 'bootstrap/user/relro-check.c',
    '-o', str(out/'relro.o')], check=True)
subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch', '--no-relax',
    *link_model, '-T', 'bootstrap/user/dynamic.ld', '--dynamic-linker', '/usr/libexec/ld.so',
    '-rpath', '/usr/lib', '--export-dynamic', crt0, begin, str(out/'relro.o'),
    str(out/'libport.so.1.0'), str(shared_libc), 'build/compiler-rt/libcompiler_rt.a',
    end, '-o', str(stage/'bin/relro-check')], check=True)
shutil.copy2(root/'bootstrap/user/dynamic-check.sh', stage/'etc/dynamic-check.sh')
if args.pie:
    path = stage/'etc/dynamic-check.sh'
    path.write_text(path.read_text().replace('/bin/dynamic-check\n', '/bin/dynamic-check\n/bin/dynamic-check\n'))
subprocess.run(['python3', 'tools/check-elf-layout.py',
    str(stage/'bin/dynamic-check'), str(stage/'bin/relro-check'),
    *[str(stage/'dynamic/bin'/name) for name in ('echo','cat','pwd','printf')]], check=True)
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/'+prefix+'-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/init-devices.txt')))
