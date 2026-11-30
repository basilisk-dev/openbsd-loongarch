#!/usr/bin/env python3
"""Cross-build release LLVM tools and backend libraries using OpenBSD's source lists."""
import argparse
import concurrent.futures
import os
from pathlib import Path
import re
import shutil
import shlex
import subprocess
root = Path(__file__).resolve().parent.parent
release = root/'upstream/openbsd-8.0'
llvm = release/'gnu/llvm/llvm'
rules = release/'gnu/usr.bin/clang'
sdk = root/'build/cross-sdk'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--jobs', type=int, default=8)
parser.add_argument('--backend', action='store_true', help='also build all five LoongArch backend libraries')
args = parser.parse_args()
out = root/'build/native-llvm'
out.mkdir(exist_ok=True)
inc = out/'include'
config = inc/'llvm/Config'
config.mkdir(parents=True, exist_ok=True)
for name in ('config.h','abi-breaking.h'):
    shutil.copy2(rules/'include/llvm/Config'/name, config/name)
text = (rules/'include/llvm/Config/llvm-config.h.in').read_text()
text += '\n#define LLVM_DEFAULT_TARGET_TRIPLE "loongarch64-unknown-openbsd8.0"\n#define LLVM_HOST_TRIPLE LLVM_DEFAULT_TARGET_TRIPLE\n#define LLVM_NATIVE_ARCH LoongArch\n'
for suffix, symbol in [('ASMPARSER','AsmParser'),('ASMPRINTER','AsmPrinter'),('DISASSEMBLER','Disassembler'),('TARGET','Target'),('TARGETINFO','TargetInfo'),('TARGETMC','TargetMC')]:
    text += f'#define LLVM_NATIVE_{suffix} LLVMInitializeLoongArch{symbol}\n'
header = config/'llvm-config.h'
contents = text+'\n#endif\n'
if not header.exists() or header.read_text() != contents:
    header.write_text(contents)
for name, macro in [('AsmParsers','LLVM_ASM_PARSER'),('AsmPrinters','LLVM_ASM_PRINTER'),('Disassemblers','LLVM_DISASSEMBLER'),('Targets','LLVM_TARGET')]:
    header = config/(name+'.def')
    contents = f'{macro}(LoongArch)\n#undef {macro}\n'
    if not header.exists() or header.read_text() != contents:
        header.write_text(contents)
flags = [str(sdk/'bin/loongarch64-openbsd-clang++'), '-O2', '-DNDEBUG',
    '-fno-exceptions','-fno-rtti','-DBLAKE3_NO_AVX512','-DBLAKE3_NO_AVX2',
    '-DBLAKE3_NO_SSE41','-DBLAKE3_NO_SSE2', '-D_LIBCPP_USE_LOWER_DEQUE_BLOCK_SIZE']
includes = [inc,llvm/'include',llvm/'include/llvm/ADT',llvm/'include/llvm/Support',
    llvm/'include/llvm/TableGen', llvm/'../siphash/include', llvm/'utils/TableGen']
flags += ['-I'+str(p) for p in includes]
# Bootstrap the generated value-type header with the host generator.
vt = inc/'llvm/CodeGen/GenVT.inc'
vt.parent.mkdir(parents=True, exist_ok=True)
temporary = vt.with_suffix('.tmp')
subprocess.run([os.environ.get('LLVM_TBLGEN', 'llvm-tblgen'), '-gen-vt',
    str(llvm/'include/llvm/CodeGen/ValueTypes.td'), '-o', str(temporary)], check=True)
if not vt.exists() or temporary.read_bytes() != vt.read_bytes():
    temporary.replace(vt)
else:
    temporary.unlink()
components = ['libLLVMDemangle','libLLVMSupport','libLLVMTableGen','llvm-min-tblgen','llvm-tblgen']
if args.backend:
    # Use the release rules for common IR tables and the port's backend rules.
    for directory in ('IR', 'Analysis', 'LoongArch'):
        generated = inc/'llvm'/directory
        generated.mkdir(parents=True, exist_ok=True)
        rule = (root/'port/gnu/usr.bin/clang' if directory == 'LoongArch' else rules)/'include/llvm'/directory/'Makefile'
        body = rule.read_text().replace('${.OBJDIR}/../../../llvm-tblgen/llvm-tblgen', '${LLVM_TBLGEN}')
        body = re.sub(r'^LLVM_SRCS=.*$', 'LLVM_SRCS='+str(llvm), body, flags=re.M)
        makefile = generated/'Makefile'
        makefile.write_text(body)
        with (generated/'generate.log').open('w') as log:
            subprocess.run([str(root/'build/host/make/make'), '-r', '-m', str(release/'share/mk'), '-f', str(makefile), '-j', str(args.jobs), 'all'],
                cwd=generated, check=True, stdout=log, stderr=subprocess.STDOUT,
                env=dict(os.environ, MACHINE='loongarch64', MACHINE_ARCH='loongarch64', MACHINE_CPU='loongarch64', COMPILER_VERSION='clang', LLVM_SRCS=str(llvm), LLVM_TBLGEN=os.environ.get('LLVM_TBLGEN', 'llvm-tblgen')))
    components += ['libLLVMLoongArch'+part for part in ('Info','Desc','AsmParser','Disassembler','CodeGen')]
archives = []
for component in components:
    source = rules/component
    dest = out/component
    dest.mkdir(exist_ok=True)
    rule = root/'port/gnu/usr.bin/clang'/component/'Makefile'
    if not rule.exists(): rule = source/'Makefile'
    body = rule.read_text().replace('.include <bsd.lib.mk>','').replace('.include <bsd.prog.mk>','')
    query = dest/'sources.mk'
    query.write_text('COMPILER_VERSION=clang\nMACHINE=loongarch64\nMACHINE_ARCH=loongarch64\nLLVM_SRCS='+str(llvm)+'\n'+body+'\nSELECTED:=${SRCS}\n')
    names = subprocess.check_output([str(root/'build/host/make/make'),'-r','-m',str(release/'share/mk'),'-f',str(query),'-V','SELECTED'],cwd=source if source.exists() else rules,text=True).split()
    expanded = body.replace('\\\n',' ').replace('${.CURDIR}',str(source)).replace('${LLVM_SRCS}',str(llvm))
    paths = [Path(p).resolve() for line in expanded.splitlines() if line.startswith('.PATH:') for p in line.split(':',1)[1].split()]
    aliases = dict(re.findall(r'^(\w+\.cpp):\n\s+ln -s (\S+) \$@',expanded,re.M))
    def compile(name):
        path = Path(aliases[name]) if name in aliases else next(p/name for p in paths if (p/name).exists())
        obj = dest/(Path(name).stem+'.o')
        lang = ['-std=c++17'] if name.endswith('.cpp') else ['-x','c']
        deps = obj.with_suffix('.d')
        component_flags = ['-I'+str(inc/'llvm/LoongArch'), '-I'+str(llvm/'lib/Target/LoongArch')] if component.startswith('libLLVMLoongArch') else []
        cmd = flags+component_flags+lang+['-MMD','-MF',str(deps),'-c',str(path),'-o',str(obj)]
        # Reuse only objects whose complete command and source are unchanged.
        stamp = obj.with_suffix('.cmd')
        signature = repr(cmd)
        if obj.exists() and stamp.exists() and deps.exists() and stamp.read_text() == signature:
            dependencies = shlex.split(deps.read_text().replace('\\\n',' ').split(':',1)[1])
            if all(Path(p).exists() and Path(p).stat().st_mtime <= obj.stat().st_mtime for p in dependencies):
                return obj,0,''
        result = subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        if result.returncode == 0: stamp.write_text(signature)
        return obj,result.returncode,result.stdout
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(compile,names))
    (dest/'build.log').write_text(''.join(log for _,_,log in results))
    if any(code for _,code,_ in results):
        raise SystemExit(f'{component} failed: {dest}/build.log')
    objects = [str(obj) for obj,_,_ in results]
    if component.startswith('lib'):
        archive = dest/(component+'.a')
        archive.unlink(missing_ok=True)
        subprocess.run(['llvm-ar','rcsD',str(archive),*objects],check=True)
        archives.append(str(archive))
    else:
        (out/'bin').mkdir(exist_ok=True)
        cmd = [str(sdk/'bin/loongarch64-openbsd-clang++'),*objects,'-Wl,--start-group',*archives,'-Wl,--end-group','-lz','-o',str(out/'bin'/component)]
        with (dest/'link.log').open('w') as log:
            subprocess.run(cmd,check=True,stdout=log,stderr=subprocess.STDOUT)
    print(f'{component}: {len(objects)} objects',flush=True)
