#!/usr/bin/env python3
"""Stage a writable-root integration image using release init and utilities."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/storage-test-root'
if stage.exists():shutil.rmtree(stage)
shutil.copytree(root/'build/init-test-root',stage,symlinks=True)
for directory, names in [('sbin',['mount','mount_ffs','fsck_ffs']),
    ('bin',['dd','cp','mv','rm','mkdir','ln','chmod','sync']),('usr/bin',['cmp'])]:
    for name in names:
        subprocess.run(['llvm-strip','--strip-debug','-o',str(stage/directory/name),
            str(root/'build/base-programs'/name/name)],check=True)
(stage/'dev/sd0a').touch()
(stage/'dev/rsd0a').touch()
(stage/'dev/sd1a').touch()
(stage/'dev/rsd1a').touch()
(stage/'etc/fstab').write_text('/dev/sd0a / ffs rw 1 1\n')
shutil.copy2(root/'bootstrap/user/storage-check.sh',stage/'etc/storage-check.sh')
manifest = root/'build/storage-devices.txt'
manifest.write_text((root/'build/init-devices.txt').read_text()+
    'dev/sd0a b 600 4 0\ndev/rsd0a c 600 13 0\n'
    'dev/sd1a b 600 4 64\ndev/rsd1a c 600 13 64\n')
subprocess.run(['python3','tools/build-root-image.py','--source',str(stage),
    '--output','build/storage-test.img'],check=True,
    env=dict(os.environ,OPENBSD_MAKEFS_DEVICE_MANIFEST=str(manifest)))
