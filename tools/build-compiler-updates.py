#!/usr/bin/env python3
"""Resume a retained compiler-build disk with current compiler adaptations."""
import argparse
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--jobs', type=int, choices=(1, 2, 4), default=2,
    help='native make parallelism (use with matching guest CPU resources)')
parser.add_argument('--rebuild-runtime', action='store_true',
    help='rebuild and install compiler-rt, C++ libraries and loader before runtime checks')
parser.add_argument('--self-rebuild', action='store_true',
    help='install the completed native compiler, clean objects, and rebuild with it')
parser.add_argument('--output', type=Path, default=root/'build/compiler-updates.img',
    help='choose a distinct output while earlier update media is mounted')
args = parser.parse_args()
stage = root/'build/compiler-updates'
if stage.exists():
    shutil.rmtree(stage)
payload = stage/'root'
(payload/'etc').mkdir(parents=True)
shutil.copy2(root/'bootstrap/user/compiler-build.sh', payload/'etc/compiler-build.sh')
shutil.copy2(root/'bootstrap/user/compiler-source-install.sh', payload/'etc/compiler-source-install.sh')
shutil.copy2(root/'bootstrap/user/clang-resource-install.sh', payload/'etc/clang-resource-install.sh')
shutil.copy2(root/'bootstrap/user/rounding-builtin-check.c', payload/'etc/rounding-builtin-check.c')
for fixture in ('compiler-runtime-build.sh', 'compiler-runtime-install.sh', 'compiler-runtime-check.sh', 'mesa-tls-check.sh',
                'cxx-dlopen-check.sh', 'cache-sync-check.c'):
    shutil.copy2(root/'bootstrap/user'/fixture, payload/'etc'/fixture)
shutil.copytree(root/'port/gnu', payload/'usr/src/gnu', symlinks=True)
shutil.copytree(root/'port/sys/arch/loongarch64/include',
                payload/'usr/src/sys/arch/loongarch64/include', symlinks=True)
if args.rebuild_runtime:
    shutil.copytree(root/'port/lib/libm', payload/'usr/src/lib/libm', symlinks=True)
    shutil.copytree(root/'port/libexec/ld.so', payload/'usr/src/libexec/ld.so', symlinks=True)
driver = payload/'usr/src/gnu/llvm/clang/lib/Driver/ToolChains/Clang.cpp'
driver.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(root/'port/gnu/llvm/clang/lib/Driver/ToolChains/Clang.cpp', driver)
(stage/'check.sh').write_text('''#!/bin/sh
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin MAKECONF=/etc/world-mk.conf
/bin/sh /mnt/root/etc/compiler-source-install.sh /mnt/root /
# Install the architecture headers needed by runtime assembly directly.
# The general includes target also regenerates unrelated library headers and
# requires world-build prerequisites not present in retained compiler roots.
install -d -o root -g bin -m 755 /usr/include/loongarch64
# Bootstrap roots can have a real machine directory instead of a symlink.
test -d /usr/include/machine
for directory in /usr/include/loongarch64 /usr/include/machine; do
    for header in /usr/src/sys/arch/loongarch64/include/*.h; do
        target=$directory/${header##*/}
        if ! cmp -s "$header" "$target"; then
            install -c -o root -g bin -m 444 "$header" "$target"
        fi
    done
done
cmp /usr/src/sys/arch/loongarch64/include/asm.h /usr/include/machine/asm.h
echo COMPILER_MACHINE_HEADERS_OK
''' + f'export COMPILER_JOBS={args.jobs}\n' +
    ('export COMPILER_REBUILD_RUNTIME=1\n' if args.rebuild_runtime else '') + ('export COMPILER_SELF_REBUILD=1\n' if args.self_rebuild else '') +
    'exec /bin/sh /etc/compiler-build.sh\n')
size = sum(p.stat().st_size for p in stage.rglob('*') if p.is_file() and not p.is_symlink())
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(args.output), '--size-mib', str(max(16, (size*2+(1<<20)-1)//(1<<20)))], check=True)
