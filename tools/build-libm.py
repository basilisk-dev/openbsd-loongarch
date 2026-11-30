#!/usr/bin/env python3
"""Build all selected release libm sources for the target."""
import concurrent.futures
import os
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
subprocess.run(['python3','tools/build-user-headers.py'],check=True)
source = root/'upstream/openbsd-8.0/lib/libm'
out = root/'build/libm'
out.mkdir(exist_ok=True)
body = (source/'Makefile').read_text().replace('.include <bsd.lib.mk>','')
body = body.replace('(${MACHINE_ARCH} == "riscv64")', '(${MACHINE_ARCH} == "riscv64") || (${MACHINE_ARCH} == "loongarch64")')
(out/'Makefile').write_text('MACHINE_ARCH=loongarch64\nMACHINE_CPU=loongarch64\n'+body+'\nSELECTED:=${SRCS}\n')
names = subprocess.check_output([str(root/'build/host/make/make'),'-r','-f',str(out/'Makefile'),'-V','SELECTED'],cwd=source,text=True).split()
(out/'sources.txt').write_text('\n'.join(names)+'\n')
flags = [os.environ.get('CLANG','clang'),'--target=loongarch64-unknown-openbsd',
    '-march=loongarch64','-mabi=lp64d','-mno-relax','-fno-pic','-fno-pie',
    '-fno-emulated-tls','-ffreestanding','-fno-stack-protector','-O2','-gdwarf-4',
    '-nostdinc','-I'+str(source/'hidden'), '-Ibuild/user-sysroot/usr/include', '-include', 'namespace.h',
    '-I'+str(source/'src'), '-I'+str(source/'src/ld128')]
search = [root/'port/lib/libm/arch/loongarch64', source/'src/ld128', source/'src']
def compile(name):
    obj = out/(Path(name).stem+'.o')
    result = subprocess.run(flags+['-c',str(next(p/name for p in search if (p/name).exists())),'-o',str(obj)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    return obj,result.returncode,result.stdout
with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
    results = list(pool.map(compile,names))
(out/'build.log').write_text(''.join(log for _,_,log in results))
if any(code for _,code,_ in results):raise SystemExit('libm failed; see build/libm/build.log')
archive=out/'libm.a.tmp'
archive.unlink(missing_ok=True)
subprocess.run(['llvm-ar','rcsD',str(archive),*[str(obj) for obj,_,_ in results]],check=True)
archive.replace(out/'libm.a')
print(f'{len(names)} libm objects: {out}/libm.a')
