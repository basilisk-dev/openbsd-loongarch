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
clang = release/'gnu/llvm/clang'
lld = release/'gnu/llvm/lld'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--jobs', type=int, default=8)
parser.add_argument('--backend', action='store_true', help='also build all five LoongArch backend libraries')
parser.add_argument('--libraries', action='store_true', help='also build the complete release libLLVM component set')
parser.add_argument('--toolchain', action='store_true', help='also build native Clang, clang-tblgen, and LLD')
args = parser.parse_args()
if args.toolchain:
    args.libraries = True
out = root/'build/native-llvm'
out.mkdir(exist_ok=True)
inc = out/'include'
config = inc/'llvm/Config'
config.mkdir(parents=True, exist_ok=True)
(inc/'llvm/Support').mkdir(parents=True, exist_ok=True)
for name in ('Extension.def', 'VCSRevision.h'):
    shutil.copy2(rules/'include/llvm/Support'/name, inc/'llvm/Support'/name)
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
# LoongArch has no target-specific MCA initializer in this release.
header = config/'TargetMCAs.def'
contents = '#undef LLVM_TARGETMCA\n'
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
if args.backend or args.libraries:
    # Use the release rules for common IR tables and the port's backend rules.
    directories = ['IR', 'Analysis', 'LoongArch']
    if args.libraries:
        directories += ['ExecutionEngine/JITLink', 'Frontend/OpenACC', 'Frontend/OpenMP', 'TargetParser', 'AMDGPU']
    for directory in directories:
        generated = inc/'llvm'/directory
        generated.mkdir(parents=True, exist_ok=True)
        rule = (root/'port/gnu/usr.bin/clang' if directory == 'LoongArch' else rules)/'include/llvm'/directory/'Makefile'
        body = re.sub(r'\$\{.OBJDIR\}/(?:\.\./)+llvm-tblgen/llvm-tblgen', '${LLVM_TBLGEN}', rule.read_text())
        body = body.replace('${LLVM_TBLGEN}', '${LLVM_TBLGEN} --write-if-changed')
        body = re.sub(r'^LLVM_SRCS=.*$', 'LLVM_SRCS='+str(llvm), body, flags=re.M)
        makefile = generated/'Makefile'
        makefile.write_text(body)
        with (generated/'generate.log').open('w') as log:
            subprocess.run([str(root/'build/host/make/make'), '-r', '-m', str(release/'share/mk'), '-f', str(makefile), '-j', str(args.jobs), 'all'],
                cwd=generated, check=True, stdout=log, stderr=subprocess.STDOUT,
                env=dict(os.environ, MACHINE='loongarch64', MACHINE_ARCH='loongarch64', MACHINE_CPU='loongarch64', COMPILER_VERSION='clang', LLVM_SRCS=str(llvm), LLVM_TBLGEN=os.environ.get('LLVM_TBLGEN', 'llvm-tblgen')))
    components += ['libLLVMLoongArch'+part for part in ('Info','Desc','AsmParser','Disassembler','CodeGen')]
if args.libraries:
    for component in re.findall(r'^\.include "../(libLLVM[^/$]+)/Makefile(?:.shared)?"', (rules/'libLLVM/Makefile').read_text(), re.M):
        if component not in components:
            components.append(component)
if args.toolchain:
    subprocess.run(['python3', str(root/'tools/build-clang-headers.py'), '--jobs', str(args.jobs)], check=True)
    (inc/'lld/Common').mkdir(parents=True, exist_ok=True)
    shutil.copy2(rules/'include/lld/Common/Version.inc', inc/'lld/Common/Version.inc')
    generated = inc/'lld/ELF'
    generated.mkdir(parents=True, exist_ok=True)
    subprocess.run([os.environ.get('LLVM_TBLGEN', 'llvm-tblgen'), '--write-if-changed',
        '-gen-opt-parser-defs', '-I'+str(llvm/'include'), str(lld/'ELF/Options.td'),
        '-o', str(generated/'Options.inc')], check=True)
    components += ['libclangSupport', 'clang-tblgen']
    for component in re.findall(r'^SUBDIR\+=(libclang\w+)$', (rules/'Makefile').read_text(), re.M):
        # libclangBasic already incorporates all target sources in this build.
        if component not in components and component != 'libclangBasicTargets':
            components.append(component)
    # The release ar/ranlib and objcopy/strip are needed by native base builds.
    generated = inc/'llvm-objcopy'
    generated.mkdir(parents=True, exist_ok=True)
    for name in ('InstallNameToolOpts', 'ObjcopyOpts', 'StripOpts', 'BitcodeStripOpts'):
        subprocess.run([os.environ.get('LLVM_TBLGEN', 'llvm-tblgen'), '--write-if-changed',
            '-gen-opt-parser-defs', '-I'+str(llvm/'include'),
            '-I'+str(llvm/'tools/llvm-objcopy'), str(llvm/'tools/llvm-objcopy'/(name+'.td')),
            '-o', str(generated/(name+'.inc'))], check=True)
    components += ['clang', 'liblldCommon', 'liblldELF', 'lld', 'libLLVMDlltoolDriver', 'libLLVMLibDriver', 'libLLVMObjCopy', 'llvm-ar', 'llvm-objcopy']
archives = []
for component in components:
    source = rules/component
    dest = out/component
    dest.mkdir(exist_ok=True)
    if component in ('libLLVMDlltoolDriver', 'libLLVMLibDriver'):
        driver = 'llvm-dlltool' if component == 'libLLVMDlltoolDriver' else 'llvm-lib'
        subprocess.run([os.environ.get('LLVM_TBLGEN', 'llvm-tblgen'), '--write-if-changed',
            '-gen-opt-parser-defs', '-I'+str(llvm/'include'),
            str(llvm/'lib/ToolDrivers'/driver/'Options.td'),
            '-o', str(dest/'Options.inc')], check=True)
    rule = root/'port/gnu/usr.bin/clang'/component/'Makefile'
    if not rule.exists(): rule = source/'Makefile'
    body = rule.read_text().replace('.include <bsd.lib.mk>','').replace('.include <bsd.prog.mk>','')
    body = body.replace('${.CURDIR}', str(source))
    body = re.sub(r'^TBLGEN=.*$', 'TBLGEN='+os.environ.get('CLANG_TBLGEN', 'clang-tblgen')+' --write-if-changed', body, flags=re.M)
    query = dest/'sources.mk'
    query.write_text('BUILDFIRST=\nCOMPILER_VERSION=clang\nMACHINE=loongarch64\nMACHINE_ARCH=loongarch64\nLLVM_SRCS='+str(llvm)+'\nCLANG_SRCS='+str(clang)+'\nLLD_SRCS='+str(lld)+'\n'+body+'\nSELECTED:=${SRCS}\nFIRST:=${BUILDFIRST}\nbootstrap-first: ${BUILDFIRST}\n')
    names = subprocess.check_output([str(root/'build/host/make/make'),'-r','-m',str(release/'share/mk'),'-f',str(query),'-V','SELECTED'],cwd=source if source.exists() else rules,text=True).split()
    first = subprocess.check_output([str(root/'build/host/make/make'),'-r','-m',str(release/'share/mk'),'-f',str(query),'-V','FIRST'],cwd=dest,text=True).split()
    if first:
        with (dest/'generate.log').open('w') as log:
            subprocess.run([str(root/'build/host/make/make'),'-r','-m',str(release/'share/mk'),'-f',str(query),'bootstrap-first'],cwd=dest,check=True,stdout=log,stderr=subprocess.STDOUT)
    if component in ('clang', 'lld', 'llvm-ar', 'llvm-objcopy'):
        driver = dest/(component+'_main.cpp')
        contents = (llvm/'cmake/modules/llvm-driver-template.cpp.in').read_text().replace('@TOOL_NAME@', component.replace('-', '_'))
        if not driver.exists() or driver.read_text() != contents:
            driver.write_text(contents)
        names.append(driver.name)
    expanded = '\n'.join(line for line in body.splitlines() if not line.lstrip().startswith('#')).replace('\\\n',' ').replace('${.CURDIR}',str(source)).replace('${LLVM_SRCS}',str(llvm)).replace('${LLVM_SRC}',str(llvm)).replace('${CLANG_INCLUDES}', '-I'+str(clang/'include')).replace('${CLANG_SRCS}',str(clang)).replace('${LLD_SRCS}',str(lld))
    paths = [Path(p).resolve() for line in expanded.splitlines() if line.startswith('.PATH:') for p in line.split(':',1)[1].split()]
    component_flags = ['-I'+str(dest)] if component.startswith(('libclang','liblld','clang')) or component in ('lld', 'libLLVMDlltoolDriver', 'libLLVMLibDriver') else []
    expanded = expanded.replace('${.OBJDIR}', str(dest))
    for line in expanded.splitlines():
        if line.startswith('CPPFLAGS'):
            component_flags += shlex.split(line.split('=', 1)[1])
    if any('$' in flag for flag in component_flags):
        raise SystemExit(f'unresolved compiler flags for {component}: {component_flags}')
    # The release defaults all OpenBSD targets to emulated TLS, which the
    # LoongArch backend rejects. Use the native static TLS ABI supported by
    # this port's loader; explicit user TLS-model options still take priority.
    clang_driver_override = None
    if component == 'libclangDriver':
        original = clang/'lib/Driver/ToolChains/Clang.cpp'
        contents = original.read_text()
        old = 'Triple.hasDefaultEmulatedTLS()))'
        new = ('Triple.hasDefaultEmulatedTLS() &&\n'
               '                   !(Triple.isOSOpenBSD() && Triple.isLoongArch64())))')
        assert contents.count(old) == 1
        contents = contents.replace(old, new)
        old = '  Args.AddLastArg(CmdArgs, options::OPT_ftlsmodel_EQ);'
        new = ('  if (Triple.isOSOpenBSD() && Triple.isLoongArch64() &&\n'
               '      !Args.hasArg(options::OPT_ftlsmodel_EQ))\n'
               '    CmdArgs.push_back("-ftls-model=initial-exec");\n' + old)
        assert contents.count(old) == 1
        contents = contents.replace(old, new)
        clang_driver_override = dest/'Clang.cpp'
        if not clang_driver_override.exists() or clang_driver_override.read_text() != contents:
            clang_driver_override.write_text(contents)
    aliases = dict(re.findall(r'^(\w+\.cpp):\n\s+ln -s (\S+) \$@',expanded,re.M))
    def compile(name):
        path = Path(aliases[name]) if name in aliases else next(p/name for p in [dest,*paths] if (p/name).exists())
        obj = dest/(Path(name).stem+'.o')
        lang = ['-std=c++17'] if name.endswith('.cpp') else ['-x','c']
        deps = obj.with_suffix('.d')
        local_flags = []
        if path.is_relative_to(release):
            overlay = root/'port'/path.relative_to(release)
            if overlay.is_file():
                local_flags += ['-iquote'+str(path.parent)]
                path = overlay
        if clang_driver_override is not None and name == 'Clang.cpp':
            path = clang_driver_override
            local_flags = ['-iquote'+str(clang/'lib/Driver/ToolChains')]
        cmd = flags+component_flags+local_flags+lang+['-MMD','-MF',str(deps),'-c',str(path),'-o',str(obj)]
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
        cmd = [str(sdk/'bin/loongarch64-openbsd-clang++'),*objects,'-Wl,--start-group',*archives,'-Wl,--end-group','-lz','-o',str(out/'bin'/('ld.lld' if component == 'lld' else component))]
        with (dest/'link.log').open('w') as log:
            subprocess.run(cmd,check=True,stdout=log,stderr=subprocess.STDOUT)
    print(f'{component}: {len(objects)} objects',flush=True)
