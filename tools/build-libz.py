#!/usr/bin/env python3
"""Build all selected release libz sources for the target."""
import concurrent.futures
import os
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
subprocess.run(['python3','tools/build-user-headers.py'],check=True)
source = root/'upstream/openbsd-8.0/lib/libz'
out = root/'build/libz'
out.mkdir(exist_ok=True)
body = (source/'Makefile').read_text().replace('.include <bsd.lib.mk>','')
(out/'Makefile').write_text(body+'\nSELECTED:=${SRCS}\n')
names = subprocess.check_output([str(root/'build/host/make/make'),'-r','-f',str(out/'Makefile'),'-V','SELECTED'],cwd=source,text=True).split()
# Perl XS modules link this bootstrap archive into shared objects.
flags = [os.environ.get('CLANG','clang'),'--target=loongarch64-unknown-openbsd',
    '-march=loongarch64','-mabi=lp64d','-mno-relax','-fPIC',
    '-fno-emulated-tls','-ffreestanding','-DHAVE_HIDDEN','-fno-stack-protector','-O2','-gdwarf-4',
    '-nostdinc','-Ibuild/user-sysroot/usr/include','-I'+str(source)]
def compile(name):
    obj = out/(Path(name).stem+'.o')
    result = subprocess.run(flags+['-c',str(source/name),'-o',str(obj)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    return obj,result.returncode,result.stdout
with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
    results = list(pool.map(compile,names))
(out/'build.log').write_text(''.join(log for _,_,log in results))
if any(code for _,code,_ in results):raise SystemExit('libz failed; see build/libz/build.log')
archive=out/'libz.a.tmp'
archive.unlink(missing_ok=True)
subprocess.run(['llvm-ar','rcsD',str(archive),*[str(obj) for obj,_,_ in results]],check=True)
archive.replace(out/'libz.a')
# Exercise every archive member; PIE objects can fail only at shared linking.
subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch',
    '--no-relax', '-shared', '--whole-archive', str(out/'libz.a'),
    '--no-whole-archive', '-o', str(out/'libz-pic-check.so')], check=True)
print(f'{len(names)} libz objects: {out}/libz.a')
