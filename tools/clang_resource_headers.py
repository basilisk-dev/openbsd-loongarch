"""Install exactly the compiler headers selected by the release make rules."""
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent.parent


def install(stage):
    release = ROOT/'upstream/openbsd-8.0'
    rule = release/'gnu/usr.bin/clang/include/clang/intrin/Makefile'
    overlay = ROOT/'port/gnu/usr.bin/clang/include/clang/intrin/Makefile'
    if overlay.is_file():
        rule = overlay
    lines = subprocess.check_output([
        str(ROOT/'build/host/make/make'), '-r', '-m', str(release/'share/mk'),
        '-f', str(rule), 'MACHINE=loongarch64', 'MACHINE_ARCH=loongarch64',
        'COMPILER_VERSION=clang', '-V', 'HEADERS', '-V', 'LLVM_V',
    ], text=True).splitlines()
    if len(lines) != 2 or not lines[1].isdigit():
        raise RuntimeError('unexpected compiler header make metadata')
    names = lines[0].split()
    source = release/'gnu/llvm/clang/lib/Headers'
    for name in names:
        if Path(name).name != name or not (source/name).is_file():
            raise RuntimeError('unresolved compiler header: ' + name)
    if not names:
        raise RuntimeError('empty compiler header list')
    destination = stage/'usr/lib/clang'/lines[1]/'include'
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True)
    for name in names:
        shutil.copy2(source/name, destination/name)
        (destination/name).chmod(0o444)
    return destination
