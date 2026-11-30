#!/usr/bin/env python3
"""Build and stage a native hid test in the release-init image."""
import os
import shutil
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
out = root / 'build/hid-check'
out.mkdir(exist_ok=True)
subprocess.run([os.environ.get('CLANG', 'clang'), '--target=loongarch64-unknown-openbsd',
    '-march=loongarch64', '-mabi=lp64d', '-mno-relax', '-fno-pic', '-fno-pie',
    '-fno-emulated-tls', '-ffreestanding', '-fno-stack-protector', '-O2', '-gdwarf-4', '-nostdinc',
    '-Ibuild/user-sysroot/usr/include', '-c', 'bootstrap/user/hid-check.c',
    '-o', str(out/'main.o')], check=True)
subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch',
    '--no-relax', '-T', 'bootstrap/user/static.ld', 'build/csu/crt0.o',
    'build/csu/crtbegin.o', str(out/'main.o'), 'build/libc/libc.a', 'build/compiler-rt/libcompiler_rt.a',
    'build/csu/crtend.o', '-o', str(out/'hid-check')], check=True)
print(out/'hid-check')

stage = root/'build/hid-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/init-test-root', stage, symlinks=True)
shutil.copy2(out/'hid-check', stage/'bin/hid-check')
(stage/'dev/wskbd0').touch()
(stage/'dev/wsmouse0').touch()
manifest = root/'build/hid-devices.txt'
manifest.write_text((root/'build/init-devices.txt').read_text() +
    'dev/wskbd0 c 600 67 0\ndev/wsmouse0 c 600 68 0\n')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/hid-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(manifest)))
