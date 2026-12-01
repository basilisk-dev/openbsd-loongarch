#!/usr/bin/env python3
"""Build the BPF loopback capture fixture."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/bpf-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/storage-test-root', stage, symlinks=True)
shutil.copy2(root/'build/base-programs/ifconfig/ifconfig', stage/'sbin/ifconfig')
subprocess.run([str(root/'build/cross-sdk/bin/loongarch64-openbsd-clang'),
    '-O2', '-Wall', '-Wextra', '-Werror', 'bootstrap/user/bpf-check.c',
    '-o', str(stage/'bin/bpf-check')], check=True)
(stage/'dev/bpf').touch()
manifest = root/'build/bpf-devices.txt'
manifest.write_text((root/'build/storage-devices.txt').read_text() + 'dev/bpf c 600 23 0\n')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/bpf-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(manifest)))
