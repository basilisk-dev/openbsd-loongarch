#!/usr/bin/env python3
"""Cross-build release llvm-size against the existing native LLVM archives."""
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
llvm = root/'upstream/openbsd-8.0/gnu/llvm/llvm'
base = root/'build/native-llvm'
out = base/'llvm-size'
out.mkdir(exist_ok=True)
subprocess.run(['llvm-tblgen', '-gen-opt-parser-defs', '-I'+str(llvm/'include'),
    str(llvm/'tools/llvm-size/Opts.td'), '-o', str(out/'Opts.inc')], check=True)
driver = out/'llvm-size_main.cpp'
driver.write_text((llvm/'cmake/modules/llvm-driver-template.cpp.in').read_text().replace('@TOOL_NAME@', 'llvm_size'))
compiler = str(root/'build/cross-sdk/bin/loongarch64-openbsd-clang++')
objects = []
for source in (llvm/'tools/llvm-size/llvm-size.cpp', driver):
    obj = out/(source.stem+'.o')
    subprocess.run([compiler, '-O2', '-std=c++17', '-DNDEBUG', '-fno-exceptions', '-fno-rtti',
        '-I'+str(base/'include'), '-I'+str(llvm/'include'), '-I'+str(out),
        '-c', str(source), '-o', str(obj)], check=True)
    objects.append(str(obj))
archives = sorted(base.glob('libLLVM*/*.a'))
if not archives:
    raise SystemExit('build the native LLVM libraries first')
subprocess.run([compiler, *objects, '-Wl,--start-group', *map(str, archives),
    '-Wl,--end-group', '-lz', '-o', str(base/'bin/llvm-size')], check=True)
print(base/'bin/llvm-size')
