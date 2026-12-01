"""Common bootstrap tools and configuration for full native release builds."""
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent.parent
PROGRAMS = (
    ('usr/bin', ('id', 'su', 'openssl', 'nc', 'grep', 'ctags', 'rpcgen', 'arch',
                 'getent', 'jot', 'comm', 'split', 'logname')),
    ('bin', ('expr', 'rmdir', 'df')),
    ('usr/sbin', ('mtree', 'dev_mkdb', 'config')),
    ('sbin', ('ldconfig', 'ifconfig', 'route')),
)

def install(stage, *, seed_generators=True):
    for directory, names in PROGRAMS:
        (stage/directory).mkdir(parents=True, exist_ok=True)
        for name in names:
            subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/directory/name),
                str(ROOT/'build/base-programs'/name/name)], check=True)
    for path, target in (('usr/bin/cpp', 'clang'), ('usr/bin/egrep', 'grep'),
                         ('usr/bin/fgrep', 'grep'), ('sbin/chown', '../bin/chmod'),
                         ('bin/chgrp', 'chmod')):
        link = stage/path
        link.unlink(missing_ok=True)
        link.symlink_to(target)
    if seed_generators:
        for name in ('m4', 'lex'):
            shutil.copy2(ROOT/'build/bootstrap-generators'/name/name, stage/'usr/bin'/name)
    (stage/'etc/ssl').mkdir(parents=True, exist_ok=True)
    for name in ('openssl.cnf', 'cert.pem', 'x509v3.cnf'):
        shutil.copy2(ROOT/'upstream/openbsd-8.0/lib/libcrypto'/name, stage/'etc/ssl'/name)
    (stage/'etc/world-mk.conf').write_text('BUILDUSER=root\nWOBJGROUP=wheel\n')
    shutil.copy2(ROOT/'bootstrap/user/world-build.sh', stage/'etc/world-build.sh')
