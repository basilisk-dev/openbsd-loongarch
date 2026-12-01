#!/usr/bin/env python3
"""Build all selected release libpcap sources for the target."""
import concurrent.futures
import os
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
subprocess.run(['python3','tools/build-user-headers.py'],check=True)
source = root/'upstream/openbsd-8.0/lib/libpcap'
out = root/'build/libpcap'
out.mkdir(exist_ok=True)
body = (source/'Makefile').read_text().replace('.include <bsd.lib.mk>','')
(out/'Makefile').write_text(body+'\nSELECTED:=${SRCS}\n')
names = subprocess.check_output([str(root/'build/host/make/make'),'-r','-f',str(out/'Makefile'),'-V','SELECTED'],cwd=source,text=True).split()
subprocess.run([str(root/'build/host/yacc/yacc'), '-d', '-p', 'pcap_yy', '-o', str(out/'grammar.c'),
                str(source/'grammar.y')], check=True)
subprocess.run(['flex', '-Ppcap_yy', '-o', str(out/'scanner.c'),
                str(source/'scanner.l')], check=True)
(out/'version.c').write_text('char pcap_version[] = "' + (source/'VERSION').read_text().strip() + '";\n')
names = [str(Path(name).with_suffix('.c')) for name in names]
defs = subprocess.check_output([str(root/'build/host/make/make'), '-r', '-f',
    str(out/'Makefile'), '-V', 'DEFS'], cwd=source, text=True).split()
flags = [os.environ.get('CLANG','clang'),'--target=loongarch64-unknown-openbsd',
    '-march=loongarch64','-mabi=lp64d','-mno-relax','-fPIE',
    '-fno-emulated-tls','-ffreestanding','-Dyylval=pcap_yylval','-fno-stack-protector','-O2','-gdwarf-4',
    '-nostdinc','-Ibuild/user-sysroot/usr/include','-I'+str(source), '-I'+str(out), *defs]
def compile(name):
    obj = out/(Path(name).stem+'.o')
    path = next(directory/name for directory in (out, source, root/'upstream/openbsd-8.0/sys/net') if (directory/name).is_file())
    result = subprocess.run(flags+['-c',str(path),'-o',str(obj)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    return obj,result.returncode,result.stdout
with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
    results = list(pool.map(compile,names))
(out/'build.log').write_text(''.join(log for _,_,log in results))
if any(code for _,code,_ in results):raise SystemExit('libpcap failed; see build/libpcap/build.log')
archive=out/'libpcap.a.tmp'
archive.unlink(missing_ok=True)
subprocess.run(['llvm-ar','rcsD',str(archive),*[str(obj) for obj,_,_ in results]],check=True)
archive.replace(out/'libpcap.a')
print(f'{len(names)} libpcap objects: {out}/libpcap.a')
