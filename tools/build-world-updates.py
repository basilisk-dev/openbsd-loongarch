#!/usr/bin/env python3
"""Stage current port/build prerequisites onto a retained world-build root."""
import argparse
from pathlib import Path
import shutil
import subprocess
from world_support import install, install_perl
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--jobs', type=int, choices=(1, 2, 4), default=1,
    help='native world make parallelism; match guest CPU and memory resources')
parser.add_argument('--native-tools', action='store_true',
    help='retain installed native utilities instead of replacing them with bootstrap binaries')
parser.add_argument('--perl-archive', type=Path, help='validated native Perl runtime archive')
parser.add_argument('--binary-tools-only', action='store_true',
    help='build and validate binary utilities on a retained compiler/world disk')
parser.add_argument('--resume-after-clean', type=Path, metavar='BUILD_LOG',
    help='reuse a retained build after its log proves generator/object setup and clean completed')
parser.add_argument('--output', type=Path, default=root/'build/world-updates.img',
    help='output image; choose a different path while prior media is mounted')
parser.add_argument('--release-stage', action='store_true',
    help='install a clean release destination and validate its file lists')
parser.add_argument('--release-kernel-config', choices=('GENERIC', 'GENERIC.MP'),
    help='release staging kernel (default: GENERIC.MP)')
args = parser.parse_args()
if args.release_stage and args.binary_tools_only:
    parser.error('select either release staging or binary tools')
if args.release_kernel_config and not args.release_stage:
    parser.error('--release-kernel-config requires --release-stage')
if args.release_stage:
    # include/Makefile installs every architecture header. Catch missing set
    # entries before starting the expensive native distribution/kernel build.
    manifest = root/'port/distrib/sets/lists/comp/md.loongarch64'
    entries = set(manifest.read_text().splitlines())
    headers = root/'port/sys/arch/loongarch64/include'
    missing = sorted(f'./usr/include/loongarch64/{p.name}'
                     for p in headers.glob('*.h')
                     if f'./usr/include/loongarch64/{p.name}' not in entries)
    if missing:
        parser.error('compiler-set manifest lacks installed headers: '+', '.join(missing))
if args.resume_after_clean:
    previous = args.resume_after_clean.read_text(errors='replace')
    for marker in ('WORLD_GENERATORS_OK:', 'WORLD_OBJECTS_OK:', 'exec make includes'):
        if marker not in previous:
            parser.error(f'resume log lacks completed stage: {marker}')

stage = root/'build/world-updates'
if stage.exists():
    shutil.rmtree(stage)
payload = stage/'root'
payload.mkdir(parents=True)
# Retain the native m4/lex already built by the generator-bootstrap run.
install(payload, seed_generators=False, seed_programs=not args.native_tools)
if args.perl_archive:
    install_perl(payload, args.perl_archive)
shutil.copytree(root/'port', payload/'usr/src', dirs_exist_ok=True)
driver = payload/'usr/src/gnu/llvm/clang/lib/Driver/ToolChains/Clang.cpp'
driver.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(root/'port/gnu/llvm/clang/lib/Driver/ToolChains/Clang.cpp', driver)
# Restore the release Makefile for fresh runs; only skip the clean already
# completed by this retained image for an explicitly evidenced continuation.
makefile = (root/'upstream/openbsd-8.0/Makefile').read_text()
if args.resume_after_clean:
    needle = '\texec ${MAKE} cleandir\n'
    if makefile.count(needle) != 1:
        raise SystemExit('unexpected release do-build clean rule')
    makefile = makefile.replace(needle, '\t@echo WORLD_REUSE_CLEAN: prior clean stage retained\n')
(payload/'usr/src/Makefile').write_text(makefile)
(stage/'check.sh').write_text('''#!/bin/sh
set -eu
cp -Rp /mnt/root/. /
export WORLD_JOBS=@JOBS@
exec /bin/sh /etc/world-build.sh MODE
'''.replace('MODE', '--resume-after-clean' if args.resume_after_clean else '').replace('@JOBS@', str(args.jobs)))
if args.binary_tools_only:
    (stage/'check.sh').write_text('''#!/bin/sh
set -eu
export MAKECONF=/etc/world-mk.conf
ulimit -d 6291456
trap 'status=$?; sync; if test "$status" -ne 0; then echo BINARY_TOOLS_FAILED: status $status; /sbin/halt -p; fi' EXIT
cp -Rp /mnt/root/. /
/sbin/ldconfig
/bin/sh /etc/binary-tools-check.sh --build
sync
''')
if args.release_stage:
    (stage/'check.sh').write_text('''#!/bin/sh
set -eu
cp -Rp /mnt/root/. /
exec /bin/sh /etc/release-stage.sh KERNEL_CONFIG
'''.replace('KERNEL_CONFIG', args.release_kernel_config or 'GENERIC.MP'))
size = sum(p.stat().st_size for p in stage.rglob('*') if p.is_file() and not p.is_symlink())
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(args.output), '--size-mib', str(max(64, (size*2+(1<<20)-1)//(1<<20)))], check=True)
