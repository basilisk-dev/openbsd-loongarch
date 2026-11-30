#!/usr/bin/env python3
"""Stage release account tools/getty/login with a minimal test rc script."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
release = root/'upstream/openbsd-8.0'
stage = root/'build/login-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/storage-test-root', stage, symlinks=True)
for directory in ('usr/sbin', 'usr/libexec/auth', 'root', 'home/porttest',
                  'var/run', 'var/log', 'var/empty', 'var/mail', 'tmp'):
    (stage/directory).mkdir(parents=True, exist_ok=True)
(stage/'tmp').chmod(0o1777)
for directory, names in [('usr/sbin', ['pwd_mkdb']), ('usr/bin', ['id', 'login', 'su', 'encrypt']),
                         ('usr/libexec', ['getty']), ('usr/libexec/auth', ['login_passwd'])]:
    for name in names:
        subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/directory/name),
            str(root/'build/base-programs'/name/name)], check=True)
for name in ('usr/bin/su', 'usr/libexec/auth/login_passwd'):
    (stage/name).chmod(0o4555)
for name in ('gettytab', 'group'):
    shutil.copy2(release/'etc'/name, stage/'etc'/name)
shutil.copy2(release/'etc/etc.riscv64/login.conf', stage/'etc/login.conf')
# rc supplies a bcrypt password for the isolated test root account.
# The additional account is locked and used only by root's su test.
(stage/'etc/master.passwd.seed').write_text(''.join(
    line for line in (release/'etc/master.passwd').read_text().splitlines(True)
    if not line.startswith('root:'))+
    'porttest:*:1000:1000::0:0:Port test:/home/porttest:/bin/ksh\n')
(stage/'etc/master.passwd.seed').chmod(0o600)
with (stage/'etc/group').open('a') as f:
    f.write('porttest:*:1000:\n')
(stage/'etc/ttys').write_text('console "/usr/libexec/getty std.9600" vt100 on secure\n')
for name in ('utmp',):
    (stage/'var/run'/name).touch()
for name in ('wtmp', 'lastlog', 'failedlogin'):
    (stage/'var/log'/name).touch()
(stage/'etc/motd').write_text('LoongArch login integration fixture\n')
shutil.copy2(root/'bootstrap/user/login-rc.sh', stage/'etc/rc')
shutil.copy2(root/'bootstrap/user/login-check.sh', stage/'etc/login-check.sh')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/login-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
