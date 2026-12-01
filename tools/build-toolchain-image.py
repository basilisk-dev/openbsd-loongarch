#!/usr/bin/env python3
"""Stage the native compiler, static/shared SDK, and in-guest compilation checks."""
import os
import re
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
for name in ('clang', 'ld.lld', 'llvm-ar', 'llvm-objcopy', 'llvm-size'):
    binary = root/'build/native-llvm/bin'/name
    if not binary.is_file():
        raise SystemExit(f'Missing native tool: {binary}; run make native-toolchain first')
stage = root/'build/toolchain-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/utils-test-root', stage, symlinks=True)
(stage/'tmp').mkdir(exist_ok=True)
(stage/'tmp').chmod(0o1777)
for name in ('clang', 'ld.lld', 'llvm-ar', 'llvm-objcopy', 'llvm-size'):
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'usr/bin'/name),
                    str(root/'build/native-llvm/bin'/name)], check=True)
for alias, target in [('clang++','clang'), ('cc','clang'), ('c++','clang'), ('ld','ld.lld'), ('ar','llvm-ar'), ('ranlib','llvm-ar'), ('strip','llvm-objcopy'), ('size','llvm-size')]:
    path = stage/'usr/bin'/alias
    path.unlink(missing_ok=True)
    path.symlink_to(target)
for source, name in [('make', 'make'), ('xinstall', 'install'), ('stat', 'stat')]:
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'usr/bin'/name),
        str(root/'build/base-programs'/source/source)], check=True)
(stage/'usr/sbin').mkdir(parents=True, exist_ok=True)
subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'usr/sbin/pwd_mkdb'),
    str(root/'build/base-programs/pwd_mkdb/pwd_mkdb')], check=True)
for name in ('group', 'master.passwd'):
    shutil.copy2(root/'upstream/openbsd-8.0/etc'/name, stage/'etc'/name)
(stage/'etc/master.passwd').chmod(0o600)
shutil.copytree(root/'upstream/openbsd-8.0/share/mk', stage/'usr/share/mk')
shutil.copy2(root/'port/share/mk/bsd.own.mk', stage/'usr/share/mk/bsd.own.mk')
for directory in ('bin/echo', 'bin/pwd', 'usr.bin/uname', 'bin/ksh', 'bin/ls', 'bin/pax'):
    source = root/'upstream/openbsd-8.0'/directory
    shutil.copytree(source, stage/'usr/src'/directory, ignore=shutil.ignore_patterns('CVS'))
    parent_rules = source.parent/'Makefile.inc'
    if parent_rules.exists():
        shutil.copy2(parent_rules, (stage/'usr/src'/directory).parent/'Makefile.inc')
for path in (root/'upstream/openbsd-8.0/lib/libc/gen').glob('*.h'):
    target = stage/'usr/src/lib/libc/gen'/path.name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, target)
shutil.copy2(root/'bootstrap/user/toolchain-mk.conf', stage/'etc/toolchain-mk.conf')
# Materialize workspace header links; omit kernel sources and build metadata.
source = root/'build/user-sysroot/usr/include'
for directory, dirs, files in os.walk(source, followlinks=True):
    relative = Path(directory).relative_to(source)
    # Match the release include/Makefile exclusions for installed kernel headers.
    dirs[:] = [name for name in dirs if name != 'CVS' and
               (relative/name).as_posix() not in ('dev/microcode', 'dev/pci/drm')]
    for name in files:
        if relative.parts[:1] != ('c++',) and Path(name).suffix not in ('.h', '.inc', '.def'):
            continue
        target = stage/'usr/include'/relative/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(directory)/name, target)
shutil.copytree(root/'build/cross-sdk/sysroot/usr/lib', stage/'usr/lib', dirs_exist_ok=True)
# The release driver uses crt0/crtbegin for both PIE and non-PIE executables.
for source, name in [('Scrt0', 'crt0'), ('crtbeginP', 'crtbegin'), ('crtendP', 'crtend'),
                     ('crtbeginS', 'crtbeginS'), ('crtendS', 'crtendS'), ('rcrt0', 'rcrt0')]:
    shutil.copy2(root/'build/csu'/(source+'.o'), stage/'usr/lib'/(name+'.o'))
shutil.copy2(root/'build/libc-pie/libc.a', stage/'usr/lib/libc.a')
for directory, name in [('curses','curses'), ('libkvm','kvm')]:
    shutil.copy2(root/'build'/directory/('lib'+name+'.a'), stage/'usr/lib'/('lib'+name+'.a'))
version = dict(re.findall(r'^(major|minor)=(\d+)',
    (root/'upstream/openbsd-8.0/lib/libc/shlib_version').read_text(), re.M))
soname = 'libc.so.'+version['major']+'.'+version['minor']
shutil.copy2(root/'build/libc-pic'/soname, stage/'usr/lib'/soname)
(stage/'usr/lib/libc.so').symlink_to(soname)
for directory, name in (('libcxx-pic', 'c++'), ('libcxxabi-pic', 'c++abi'),
                        ('pthread', 'pthread'), ('libm-pic', 'm')):
    matches = list((root/'build'/directory).glob('lib'+name+'.so.*'))
    if len(matches) != 1:
        raise SystemExit(f'expected one shared {name} library in {directory}')
    shutil.copy2(matches[0], stage/'usr/lib'/matches[0].name)
    link = stage/'usr/lib'/('lib'+name+'.so')
    link.unlink(missing_ok=True)
    link.symlink_to(matches[0].name)
(stage/'usr/libexec').mkdir(parents=True, exist_ok=True)
shutil.copy2(root/'build/ldso/ld.so', stage/'usr/libexec/ld.so')
resource = stage/'usr/lib/clang/22/include'
resource.mkdir(parents=True, exist_ok=True)
for path in (root/'upstream/openbsd-8.0/gnu/llvm/clang/lib/Headers').iterdir():
    if path.is_file() and (path.suffix in ('.h', '.inc') or path.name == 'module.modulemap'):
        shutil.copy2(path, resource/path.name)
for name in ('sdk-check.c', 'cxx-check.cpp', 'toolchain-check.sh', 'static.ld', 'dynamic-check.c', 'dynamic-lib.c', 'dynamic-late.c', 'relro-check.c', 'static-pie-check.c', 'elf-file-check.c'):
    shutil.copy2(root/'bootstrap/user'/name, stage/'etc'/name)
size = sum(path.stat().st_size for path in stage.rglob('*') if path.is_file() and not path.is_symlink())
size_mib = max(256, ((size*2 + (1<<20)-1)//(1<<20)))
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/toolchain-test.img', '--size-mib', str(size_mib)], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
