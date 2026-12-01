#!/usr/bin/env python3
"""Stage the release vnode-disk tool and a nested FFS image."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/vnd-test-root'
nested = root/'build/vnd-nested-root'
for path in (stage, nested):
    if path.exists():
        shutil.rmtree(path)
nested.mkdir()
pattern = bytes((i * 19 + i // 173) & 255 for i in range(65553))
(nested/'original').write_bytes(pattern)
shutil.copytree(root/'build/storage-test-root', stage, symlinks=True)
(stage/'expected').write_bytes(pattern)
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(nested),
    '--output', str(stage/'nested.img'), '--size-mib', '16'], check=True)
for name in ('vnconfig', 'umount'):
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'sbin'/name),
        str(root/'build/base-programs'/name/name)], check=True)
shutil.copy2(root/'bootstrap/user/vnd-check.sh', stage/'etc/vnd-check.sh')
nodes = []
for prefix, kind, major in (('vnd', 'b', 14), ('rvnd', 'c', 41)):
    for part, minor in (('a', 0), ('c', 2)):
        name = prefix+'0'+part
        (stage/'dev'/name).touch()
        nodes.append(f'dev/{name} {kind} 600 {major} {minor}\n')
manifest = root/'build/vnd-devices.txt'
manifest.write_text((root/'build/storage-devices.txt').read_text() + ''.join(nodes))
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/vnd-test.img', '--size-mib', '64'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(manifest)))
