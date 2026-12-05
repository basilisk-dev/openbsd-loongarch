#!/usr/bin/env python3
"""Validate LoongArch native compiler build selection and generate backend tables.

This checks the build rules, not a complete native compiler build.
"""
import os
from pathlib import Path
import re
import subprocess
import tempfile
from llvm_overlay import prepare

root = Path(__file__).resolve().parent.parent
release = root/'upstream/openbsd-8.0'
port = root/'port/gnu/usr.bin/clang'
llvm = prepare(root)/'llvm'
backend = llvm/'lib/Target/LoongArch'
out = root/'build/compiler-rules'
out.mkdir(exist_ok=True)
make = [str(root/'build/host/make/make'), '-r', '-m', str(release/'share/mk')]
def variable(file, name, arch='loongarch64'):
    query = out/'query.mk'
    query.write_text(f'.include "{file}"\nSELECTED:=${{{name}}}\n')
    return subprocess.check_output(make + ['-f', str(query), '-V', 'SELECTED'], cwd=out, text=True,
        env=dict(os.environ, MACHINE=arch, MACHINE_ARCH=arch, MACHINE_CPU=arch, COMPILER_VERSION='clang')).strip()
assert variable(port/'Makefile.arch', 'LLVM_ARCH') == 'LoongArch'
libs = variable(port/'Makefile.arch', 'BACKEND_LIBS').split()
expected = {'LLVMLoongArch'+kind for kind in ('AsmParser','CodeGen','Desc','Disassembler','Info')}
assert expected <= set(libs), libs
assert not any('LoongArchUtils' in name for name in libs), libs
for arch, selected in [('amd64','X86'), ('aarch64','AArch64'), ('riscv64','RISCV')]:
    assert variable(port/'Makefile.arch', 'LLVM_ARCH', arch) == selected
count = 0
for kind, subdir in [('CodeGen',''), ('AsmParser','AsmParser'), ('Desc','MCTargetDesc'),
                     ('Disassembler','Disassembler'), ('Info','TargetInfo')]:
    selected = variable(port/('libLLVMLoongArch'+kind)/'Makefile', 'SRCS').split()
    cmake = (backend/subdir/'CMakeLists.txt').read_text()
    expected = re.findall(r'^  (\w+\.cpp)$', cmake, re.M)
    assert sorted(selected) == sorted(expected), (kind, selected, expected)
    assert all((backend/subdir/name).is_file() for name in selected)
    count += len(selected)
file = port/'include/llvm/LoongArch/Makefile'
headers = variable(file, 'HDRS').split()
expected = re.findall(r'tablegen\(LLVM (\w+\.inc) ', (backend/'CMakeLists.txt').read_text())
expected += ['LoongArchGenRegisterInfo'+part+'.inc' for part in ('Enums','Header','MCDesc','TargetDesc')]
assert sorted(headers) == sorted(expected), (headers, expected)
# Force regeneration so stale outputs cannot hide a broken rule.
for name in headers:
    (out/name).unlink(missing_ok=True)
cmd = make + ['-f', str(file), '-j', '4', 'all']
with (out/'tablegen.log').open('w') as log:
    subprocess.run(cmd, cwd=out, stdout=log, stderr=subprocess.STDOUT, check=True,
        env=dict(os.environ, MACHINE='loongarch64', MACHINE_ARCH='loongarch64', MACHINE_CPU='loongarch64', COMPILER_VERSION='clang',
            TABLEGEN_RULES=str(file), LLVM_SRCS=str(llvm), LLVM_TBLGEN=os.environ.get('LLVM_TBLGEN','llvm-tblgen')))
assert all((out/name).stat().st_size > 0 for name in headers)
(out/'LoongArchGenRegisterInfoEnums.inc').unlink()
with (out/'tablegen.log').open('a') as log:
    subprocess.run(cmd, cwd=out, stdout=log, stderr=subprocess.STDOUT, check=True,
        env=dict(os.environ, MACHINE='loongarch64', MACHINE_ARCH='loongarch64', MACHINE_CPU='loongarch64', COMPILER_VERSION='clang',
            TABLEGEN_RULES=str(file), LLVM_SRCS=str(llvm), LLVM_TBLGEN=os.environ.get('LLVM_TBLGEN','llvm-tblgen')))
assert (out/'LoongArchGenRegisterInfoEnums.inc').stat().st_size > 0
# Changing an included target definition must invalidate an existing table,
# without touching the top-level .td or any pristine source.
with tempfile.TemporaryDirectory(prefix='loongarch-table-deps-') as directory:
    temp = Path(directory)
    private = temp/'llvm'
    target = private/'lib/Target/LoongArch'
    target.mkdir(parents=True)
    (private/'include').symlink_to(llvm/'include')
    for source in backend.iterdir():
        if source.name == 'LoongArchInstrInfo.td':
            (target/source.name).write_bytes(source.read_bytes())
        else:
            (target/source.name).symlink_to(source)
    obj = temp/'obj'
    obj.mkdir()
    env = dict(os.environ, MACHINE='loongarch64', MACHINE_ARCH='loongarch64',
               MACHINE_CPU='loongarch64', COMPILER_VERSION='clang',
               TABLEGEN_RULES=str(file), LLVM_SRCS=str(private),
               LLVM_TBLGEN=os.environ.get('LLVM_TBLGEN', 'llvm-tblgen'))
    dependency_cmd = make + ['-f', str(file), 'LoongArchGenInstrInfo.inc']
    with (out/'dependency-check.log').open('w') as log:
        subprocess.run(dependency_cmd, cwd=obj, env=env, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
        generated = obj/'LoongArchGenInstrInfo.inc'
        top_mtime = (target/'LoongArch.td').stat().st_mtime_ns
        included = target/'LoongArchInstrInfo.td'
        with included.open('a') as stream:
            stream.write('\nlet hasSideEffects = 0, mayLoad = 0, mayStore = 0 in\n'
                         'def DependencyProbe : Pseudo<(outs), (ins), []>;\n')
        stamp = generated.stat().st_mtime + 2
        os.utime(included, (stamp, stamp))
        subprocess.run(dependency_cmd, cwd=obj, env=env, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
        assert 'DependencyProbe' in generated.read_text()
        assert (target/'LoongArch.td').stat().st_mtime_ns == top_mtime
# Keep the cross-build change narrowly scoped to the data-model classification.
original = '\n'.join(line.rstrip() for line in
    (release/'Makefile.cross').read_text().splitlines()) + '\n'
assert (root/'port/Makefile.cross').read_text() == original.replace(
    'LP64_ARCH = aarch64 amd64 alpha mips64',
    'LP64_ARCH = aarch64 amd64 alpha loongarch64 mips64')
print(f'PASS: LoongArch selection, {count} backend sources, {len(headers)} generated tables, transitive dependency rebuild; existing target selections retained')
