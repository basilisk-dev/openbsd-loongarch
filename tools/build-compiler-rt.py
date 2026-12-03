#!/usr/bin/env python3
"""Build release compiler-rt with the generic LoongArch/binary128 selection."""
import concurrent.futures
import os
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
out = root/'build/compiler-rt'
out.mkdir(exist_ok=True)
release = root/'upstream/openbsd-8.0'
source = release/'gnu/lib/libcompiler_rt'
builtins = release/'gnu/llvm/compiler-rt/lib/builtins'
# Evaluate the same port selection used by the native release build.
# Disable only bsd.lib.mk's host build recipes; compilation is below.
makefile = (root/'port/gnu/lib/libcompiler_rt/Makefile').read_text()
makefile = makefile.replace('.include <bsd.lib.mk>', '')
makefile = 'MACHINE=loongarch64\nMACHINE_ARCH=loongarch64\nCOMPILER_VERSION=clang\nBUILD_CLANG=yes\n' + makefile
makefile += '\nSELECTED_SRCS:=${SRCS}\n'
(out/'Makefile').write_text(makefile)
cmd = [str(root/'build/host/make/make'), '-r', '-m', str(release/'share/mk'),
       '-f', str(out/'Makefile'), '-V', 'SELECTED_SRCS']
names = sorted(set(subprocess.check_output(cmd, cwd=source, text=True).split()))
assert names and 'multf3.c' in names
(out/'sources.txt').write_text('\n'.join(names)+'\n')
flags = [os.environ.get('CLANG', 'clang'), '--target=loongarch64-unknown-openbsd',
    '-march=loongarch64', '-mabi=lp64d', '-mno-relax', '-fPIC',
    '-fno-emulated-tls', '-ffreestanding', '-fno-stack-protector', '-O2',
    '-std=gnu11', '-fvisibility=hidden', '-DVISIBILITY_HIDDEN', '-nostdinc',
    '-Ibuild/user-sysroot/usr/include', '-I'+str(builtins),
    '-idirafter', str(release/'gnu/llvm/clang/lib/Headers')]
def compile(name):
    path = builtins/'loongarch64'/name
    if not path.exists():
        path = builtins/name
    overlay = root/'port'/path.relative_to(release)
    if overlay.is_file():
        path = overlay
    obj = out/(Path(name).stem+'.o')
    result = subprocess.run(flags+['-c', str(path), '-o', str(obj)],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return name, result.returncode, result.stdout
with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
    results = list(pool.map(compile, names))
(out/'build.log').write_text(''.join(name+'\n'+log for name, _, log in results))
failed = [name for name, code, _ in results if code]
if failed:
    raise SystemExit('Failed: '+', '.join(failed)+'; see build/compiler-rt/build.log')
archive = out/'libcompiler_rt.a.tmp'
archive.unlink(missing_ok=True)
subprocess.run([os.environ.get('LLVM_AR', 'llvm-ar'), 'rcsD', str(archive),
    *[str(out/(Path(name).stem+'.o')) for name in names]], check=True)
archive.replace(out/'libcompiler_rt.a')
print(f'{len(names)} compiler-rt objects: {out}/libcompiler_rt.a')
