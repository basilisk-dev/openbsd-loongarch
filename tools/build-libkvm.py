#!/usr/bin/env python3
"""Build all selected release libkvm sources for the target."""
import concurrent.futures
import os
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
subprocess.run(['python3','tools/build-user-headers.py'],check=True)
source = root/'upstream/openbsd-8.0/lib/libkvm'
out = root/'build/libkvm'
out.mkdir(exist_ok=True)
md = root/'port/lib/libkvm'
body = (source/'Makefile').read_text().replace('.include <bsd.lib.mk>','')
(out/'Makefile').write_text('MACHINE=loongarch64\nMACHINE_ARCH=loongarch64\nMACHINE_CPU=loongarch64\n'+body+'\nSELECTED:=${SRCS}\n')
names = subprocess.check_output([str(root/'build/host/make/make'),'-r','-f',str(out/'Makefile'),'-V','SELECTED'],cwd=source,text=True).split()
flags = [os.environ.get('CLANG','clang'),'--target=loongarch64-unknown-openbsd',
    '-march=loongarch64','-mabi=lp64d','-mno-relax','-fno-pic','-fno-pie',
    '-fno-emulated-tls','-ffreestanding','-fno-stack-protector','-O2','-gdwarf-4',
    '-nostdinc','-D_LIBKVM','-Ibuild/user-sysroot/usr/include','-I'+str(source)]
def compile(name):
    obj = out/(Path(name).stem+'.o')
    result = subprocess.run(flags+['-c',str((md if (md/name).exists() else source)/name),'-o',str(obj)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    return obj,result.returncode,result.stdout
with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
    results = list(pool.map(compile,names))
(out/'build.log').write_text(''.join(log for _,_,log in results))
if any(code for _,code,_ in results):raise SystemExit('libkvm failed; see build/libkvm/build.log')
archive=out/'libkvm.a.tmp'
archive.unlink(missing_ok=True)
subprocess.run(['llvm-ar','rcsD',str(archive),*[str(obj) for obj,_,_ in results]],check=True)
archive.replace(out/'libkvm.a')
print(f'{len(names)} libkvm objects: {out}/libkvm.a')
