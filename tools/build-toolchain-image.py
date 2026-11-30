#!/usr/bin/env python3
"""Stage the native compiler, static SDK, and in-guest compilation checks."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
for name in ('clang', 'ld.lld'):
    binary = root/'build/native-llvm/bin'/name
    if not binary.is_file():
        raise SystemExit(f'Missing native tool: {binary}; run make native-toolchain first')
stage = root/'build/toolchain-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/utils-test-root', stage, symlinks=True)
(stage/'tmp').mkdir(exist_ok=True)
(stage/'tmp').chmod(0o1777)
for name in ('clang', 'ld.lld'):
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'usr/bin'/name),
                    str(root/'build/native-llvm/bin'/name)], check=True)
for alias, target in [('clang++','clang'), ('cc','clang'), ('c++','clang'), ('ld','ld.lld')]:
    path = stage/'usr/bin'/alias
    path.unlink(missing_ok=True)
    path.symlink_to(target)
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
resource = stage/'usr/lib/clang/22/include'
resource.mkdir(parents=True, exist_ok=True)
for path in (root/'upstream/openbsd-8.0/gnu/llvm/clang/lib/Headers').iterdir():
    if path.is_file() and (path.suffix in ('.h', '.inc') or path.name == 'module.modulemap'):
        shutil.copy2(path, resource/path.name)
for name in ('sdk-check.c', 'cxx-check.cpp', 'toolchain-check.sh', 'static.ld'):
    shutil.copy2(root/'bootstrap/user'/name, stage/'etc'/name)
size = sum(path.stat().st_size for path in stage.rglob('*') if path.is_file())
size_mib = max(256, ((size*2 + (1<<20)-1)//(1<<20)))
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/toolchain-test.img', '--size-mib', str(size_mib)], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
