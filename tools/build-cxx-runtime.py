#!/usr/bin/env python3
"""Cross-build the release-selected libc++abi/unwind and libc++ runtimes."""
import argparse
import concurrent.futures
import os
import re
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
release = root/'upstream/openbsd-8.0'
llvm = release/'gnu/llvm'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('libraries', nargs='*', help='libcxxabi and/or libcxx (default: both)')
parser.add_argument('--shared', action='store_true', help='build shared runtime libraries')
args = parser.parse_args()
names = args.libraries or ['libcxxabi','libcxx']
if set(names) - {'libcxxabi', 'libcxx'}:
    parser.error('unknown runtime library')
subprocess.run(['python3','tools/build-user-headers.py'],check=True)
for library in names:
    source = release/'gnu/lib'/library
    out = root/'build'/(library+'-pic' if args.shared else library)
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
        '-fno-emulated-tls','-fPIE','-fno-stack-protector','-O2','-gdwarf-4',
        '-nostdinc','-funwind-tables','-DNDEBUG','-D_LIBCPP_BUILDING_LIBRARY',
        *['-I'+str(path) for path in includes]]
    if library == 'libcxxabi':
        flags += ['-D_LIBUNWIND_HAVE_ELF_AUX_INFO','-D_LIBUNWIND_IS_NATIVE_ONLY',
            '-D_LIBCXXABI_BUILDING_LIBRARY','-D_LIBCPP_HARDENING_MODE=2']
    else:
        flags += ['-DLIBCXXABI','-DLIBCXX_BUILDING_LIBCXXABI','-D_LIBCPP_HAS_NO_TIME_ZONE_DATABASE']
    if args.shared:
        flags = [flag for flag in flags if flag != '-fPIE']
        flags += ['-fPIC', '-DPIC', '-ftls-model=initial-exec']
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
    if args.shared:
        version = dict(re.findall(r'^(major|minor)=(\d+)', (source/'shlib_version').read_text(), re.M))
        base = 'libc++abi' if library == 'libcxxabi' else 'libc++'
        soname = base+'.so.'+version['major']+'.'+version['minor']
        dependency_specs = [('libc-pic', 'libc.so.*'), ('pthread', 'libpthread.so.*')]
        if library == 'libcxx':
            dependency_specs += [('libcxxabi-pic', 'libc++abi.so.*'), ('libm-pic', 'libm.so.*')]
        dependencies = []
        for directory, pattern in dependency_specs:
            matches = list((root/'build'/directory).glob(pattern))
            if len(matches) != 1:
                raise SystemExit(f'expected one {directory}/{pattern}, found {matches}')
            dependencies += matches
        subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch',
            '--no-relax', '--shared', '--eh-frame-hdr', '-soname', soname,
            '-T', 'bootstrap/user/shared.ld', *[str(obj) for obj,_,_ in results],
            *map(str, dependencies), 'build/compiler-rt/libcompiler_rt.a',
            '-o', str(out/soname)], check=True)
        subprocess.run(['python3', 'tools/check-elf-layout.py', str(out/soname)], check=True)
        print(f'{library}: {len(files)} objects, {out/soname}')
        continue
    name = 'libc++abi.a' if library == 'libcxxabi' else 'libc++.a'
    archive = out/(name+'.tmp')
    archive.unlink(missing_ok=True)
    subprocess.run(['llvm-ar','rcsD',str(archive),*[str(obj) for obj,_,_ in results]],check=True)
    archive.replace(out/name)
    print(f'{library}: {len(files)} objects, {out/name}')
