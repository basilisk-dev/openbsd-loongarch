#!/usr/bin/env python3
"""Stage a writable-root PTM/PTY integration fixture."""
import os
from pathlib import Path
import re
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/pty-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/storage-test-root', stage, symlinks=True)
subprocess.run([str(root/'build/cross-sdk/bin/loongarch64-openbsd-clang'),
    '-O2', '-Wall', '-Wextra', '-Werror', 'bootstrap/user/pty-check.c', '-lutil',
    '-o', str(stage/'bin/pty-check')], check=True)
source = (root/'upstream/openbsd-8.0/sys/kern/tty_pty.c').read_text()
letters = re.search(r'#define TTY_LETTERS "([^"]+)"', source)[1]
suffix = re.search(r'#define TTY_SUFFIX "([^"]+)"', source)[1]
nodes = ['dev/ptm c 666 81 0\n']
(stage/'dev/ptm').touch()
for minor in range(64):
    ending = letters[minor // len(suffix)] + suffix[minor % len(suffix)]
    for prefix, major in (('pty', 6), ('tty', 5)):
        name = prefix + ending
        (stage/'dev'/name).touch()
        nodes.append(f'dev/{name} c 600 {major} {minor}\n')
manifest = root/'build/pty-devices.txt'
manifest.write_text((root/'build/storage-devices.txt').read_text() + ''.join(nodes))
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/pty-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(manifest)))
