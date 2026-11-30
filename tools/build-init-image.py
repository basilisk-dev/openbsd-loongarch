#!/usr/bin/env python3
"""Stage release init and a minimal single-user environment."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/init-test-root'
if stage.exists():shutil.rmtree(stage)
shutil.copytree(root/'build/shell-test-root',stage)
for name in ('init','reboot'):
    subprocess.run(['llvm-strip','--strip-debug','-o',str(stage/'sbin'/name),
        str(root/'build/base-programs'/name/name)],check=True)
(stage/'sbin/halt').symlink_to('reboot')
subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'usr/bin/uname'),
    str(root/'build/base-programs/uname/uname')], check=True)
(stage/'dev/null').touch()
(stage/'dev/tty').touch()
(stage/'etc/ttys').write_text('console "/usr/libexec/getty std.9600" vt100 off secure\n')
manifest = root/'build/init-devices.txt'
manifest.write_text('dev/console c 600 0 0\ndev/null c 666 2 2\ndev/tty c 666 1 0\n')
subprocess.run(['python3','tools/build-root-image.py','--source',str(stage),
    '--output','build/init-test.img'],check=True,
    env=dict(os.environ,OPENBSD_MAKEFS_DEVICE_MANIFEST=str(manifest)))
