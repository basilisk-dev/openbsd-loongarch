#!/usr/bin/env python3
"""Cross-build release ld.so with the LoongArch machine overlay."""
import concurrent.futures
import os
import re
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
subprocess.run(['python3', 'tools/build-user-headers.py'], check=True)
source = root/'upstream/openbsd-8.0/libexec/ld.so'
arch = root/'port/libexec/ld.so/loongarch64'
out = root/'build/ldso'
out.mkdir(exist_ok=True)
body = (source/'Makefile').read_text().split('\nGEN_PREFIX=')[0]
body = body.replace('.include <bsd.own.mk>', '')
body = body.replace('.include "${.CURDIR}/${MACHINE_CPU}/Makefile.inc"',
    '.include "'+str(arch/'Makefile.inc')+'"')
# The outer NOPIC conditional continues below the recipe section.
body += '\n.endif\nSELECTED:=${SRCS}\nCALLS:=${syscall}\n'
(out/'Makefile').write_text('MACHINE_ARCH=loongarch64\nMACHINE_CPU=loongarch64\n'+body)
make = [str(root/'build/host/make/make'), '-r', '-f', str(out/'Makefile')]
names = subprocess.check_output(make+['-V', 'SELECTED'], cwd=source, text=True).split()
calls = subprocess.check_output(make+['-V', 'CALLS'], cwd=source, text=True).split()
for call in calls:
    name = 'dl_'+call+'.S'
    (out/name).write_text('#include "SYS.h"\nDL_SYSCALL('+call+')\n')
    names.append(name)
flags = [os.environ.get('CLANG','clang'), '--target=loongarch64-unknown-openbsd',
    '-march=loongarch64', '-mabi=lp64d', '-mno-relax', '-fPIC', '-fno-emulated-tls',
    '-ffreestanding', '-fno-stack-protector', '-fno-builtin', '-O2', '-gdwarf-4',
    '-nostdinc', '-I'+str(arch), '-I'+str(source), '-Ibuild/user-sysroot/usr/include',
    '-I'+str(root/'upstream/openbsd-8.0/lib/libc/include'),
    '-I'+str(root/'port/lib/libc/arch/loongarch64'),
    '-DDO_CLEAN_BOOT', '-DDEF_WEAK(x)=', '-DDEF_STRONG(x)=', '-DDEF_BUILTIN(x)=',
    '-Dstrsep=_dl_strsep', '-Dstrlcat=_dl_strlcat', '-Dstrlen=_dl_strlen']
# Enable the release's existing TLS lookup case in the build copy.
resolve = (source/'resolve.c').read_text()
needle = '#if 0\n\t\t/* FALLTHROUGH */\n\tcase STT_TLS:\n#endif'
assert resolve.count(needle) == 1
(out/'resolve.c').write_text(resolve.replace(needle, '\t\t/* FALLTHROUGH */\n\tcase STT_TLS:'))
# This architecture currently resolves every PLT eagerly; disable kbind too.
loader = (source/'loader.c').read_text()
needle = '_dl_bindnow = _dl_getenv("LD_BIND_NOW", envp) != NULL;'
assert loader.count(needle) == 1
(out/'loader.c').write_text(loader.replace(needle, '_dl_bindnow = 1;'))
search = [arch, out, source, root/'upstream/openbsd-8.0/lib/libc/string']
def compile(name):
    src = next(p/name for p in search if (p/name).exists())
    obj = out/(Path(name).stem+'.o')
    extra = ['-Xclang','-no-implicit-float','-fno-vectorize','-fno-slp-vectorize'] if src.suffix == '.c' else ['-D_STANDALONE']
    result = subprocess.run(flags+extra+['-c',str(src),'-o',str(obj)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return obj,result.returncode,result.stdout
with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
    results = list(pool.map(compile, names))
(out/'build.log').write_text(''.join(log for _,_,log in results))
(out/'sources.txt').write_text('\n'.join(names)+'\n')
if any(code for _,code,_ in results):
    raise SystemExit('ld.so compile failed; see build/ldso/build.log')
cmd = [os.environ.get('LD_LLD','ld.lld'), '-m','elf64loongarch', '--no-relax',
    '--shared','-Bsymbolic','--no-undefined','-e','_dl_start',
    '--version-script='+str(source/'Symbols.map'), '-T', str(arch/'ld.script'),
    *[str(obj) for obj,_,_ in results], '-o', str(out/'ld.so')]
result = subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
with (out/'build.log').open('a') as log:
    log.write(result.stdout)
if result.returncode:
    raise SystemExit('ld.so link failed; see build/ldso/build.log')
relocations = subprocess.check_output(['llvm-readelf', '-r', str(out/'ld.so')], text=True)
(out/'relocations.txt').write_text(relocations)
if any(kind != 'R_LARCH_RELATIVE' for kind in re.findall(r'R_LARCH_\w+', relocations)):
    raise SystemExit('ld.so bootstrap requires relative-only relocations')
print(out/'ld.so')
