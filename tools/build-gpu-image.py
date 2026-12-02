#!/usr/bin/env python3
"""Build the virtio GPU framebuffer test image."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/gpu-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/init-test-root', stage, symlinks=True)
subprocess.run([str(root/'build/cross-sdk/bin/loongarch64-openbsd-clang'),
    '-O2', '-Wall', '-Wextra', '-Werror', 'bootstrap/user/gpu-check.c',
    '-o', str(stage/'bin/gpu-check')], check=True)
manifest = root/'build/gpu-devices.txt'
manifest.write_text((root/'build/init-devices.txt').read_text() + 'dev/ttyC0 c 600 12 0\n')
(stage/'dev/ttyC0').touch()
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/gpu-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(manifest)))
