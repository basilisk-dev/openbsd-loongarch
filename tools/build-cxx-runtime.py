#!/usr/bin/env python3
"""Cross-build the release-selected libc++abi/unwind and libc++ static archives."""
import argparse
import concurrent.futures
import os
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
release = root/'upstream/openbsd-8.0'
llvm = release/'gnu/llvm'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('libraries', nargs='*', help='libcxxabi and/or libcxx (default: both)')
names = parser.parse_args().libraries or ['libcxxabi','libcxx']
if set(names) - {'libcxxabi', 'libcxx'}:
    parser.error('unknown runtime library')
subprocess.run(['python3','tools/build-user-headers.py'],check=True)
for library in names:
    source = release/'gnu/lib'/library
    out = root/'build'/library
    out.mkdir(exist_ok=True)
    body = (source/'Makefile').read_text().replace('.include <bsd.lib.mk>','').replace('.include <bsd.prog.mk>','')
    (out/'Makefile').write_text('COMPILER_VERSION=clang\nBUILD_CLANG=yes\nMACHINE=loongarch64\nMACHINE_ARCH=loongarch64\n'+body+'\nSELECTED:=${SRCS}\n')
    files = subprocess.check_output([str(root/'build/host/make/make'),'-r','-m',str(release/'share/mk'),'-f',str(out/'Makefile'),'-V','SELECTED'],cwd=source,text=True).split()
    search = [llvm/'libcxxabi/src',llvm/'libunwind/src'] if library == 'libcxxabi' else [llvm/'libcxx/src',llvm/'libcxx/src/filesystem',llvm/'libcxx/src/ryu']
    includes = [llvm/'libcxx/include', llvm/'libcxxabi/include', llvm/'libunwind/include',
        release/'gnu/lib/libcxx/include/c++/v1', llvm/'libcxx', llvm/'libcxx/src',
        llvm/'libc/src', llvm/'libc', root/'build/user-sysroot/usr/include']
    flags = [os.environ.get('CLANG','clang'), '--target=loongarch64-unknown-openbsd8.0',
        '-march=loongarch64','-mabi=lp64d','-mno-relax','-mno-lsx','-mno-lasx',
        '-fno-emulated-tls','-fno-pic','-fno-pie','-fno-stack-protector','-O2','-gdwarf-4',
        '-nostdinc','-funwind-tables','-DNDEBUG','-D_LIBCPP_BUILDING_LIBRARY',
        *['-I'+str(path) for path in includes]]
    if library == 'libcxxabi':
        flags += ['-D_LIBUNWIND_HAVE_ELF_AUX_INFO','-D_LIBUNWIND_IS_NATIVE_ONLY',
            '-D_LIBCXXABI_BUILDING_LIBRARY','-D_LIBCPP_HARDENING_MODE=2']
    else:
        flags += ['-DLIBCXXABI','-DLIBCXX_BUILDING_LIBCXXABI','-D_LIBCPP_HAS_NO_TIME_ZONE_DATABASE']
    def compile(name):
        path = next(path/name for path in search if (path/name).exists())
        obj = out/(Path(name).stem+'.o')
        lang = ['-std=c++23','-nostdinc++'] if name.endswith('.cpp') else []
        result = subprocess.run(flags+lang+['-c',str(path),'-o',str(obj)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        return obj,result.returncode,result.stdout
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(compile,files))
    (out/'build.log').write_text(''.join(log for _,_,log in results))
    if any(code for _,code,_ in results):
        raise SystemExit(f'{library} failed: {out}/build.log')
    name = 'libc++abi.a' if library == 'libcxxabi' else 'libc++.a'
    archive = out/(name+'.tmp')
    archive.unlink(missing_ok=True)
    subprocess.run(['llvm-ar','rcsD',str(archive),*[str(obj) for obj,_,_ in results]],check=True)
    archive.replace(out/name)
    print(f'{library}: {len(files)} objects, {out/name}')
