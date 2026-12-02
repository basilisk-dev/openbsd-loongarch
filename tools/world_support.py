"""Common bootstrap tools and configuration for full native release builds."""
from pathlib import Path
import re
import shutil
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parent.parent
PROGRAMS = (
    ('usr/bin', ('id', 'su', 'openssl', 'nc', 'grep', 'ctags', 'rpcgen', 'arch',
                 'getent', 'jot', 'comm', 'split', 'logname', 'mandoc')),
    ('bin', ('expr', 'rmdir', 'df', 'pax')),
    ('usr/sbin', ('mtree', 'dev_mkdb', 'config')),
    ('sbin', ('ldconfig', 'ifconfig', 'route', 'mount_msdos', 'mount_cd9660', 'umount')),
)

def install(stage, *, seed_generators=True, seed_programs=True):
    if seed_programs:
        for directory, names in PROGRAMS:
            (stage/directory).mkdir(parents=True, exist_ok=True)
            for name in names:
                subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/directory/name),
                    str(ROOT/'build/base-programs'/name/name)], check=True)
        for path, target in (('usr/bin/cpp', 'clang'), ('usr/bin/egrep', 'grep'),
                             ('usr/bin/fgrep', 'grep'), ('sbin/chown', '../bin/chmod'),
                             ('bin/chgrp', 'chmod'), ('usr/bin/man', 'mandoc'),
                             ('usr/bin/apropos', 'mandoc'), ('usr/bin/whatis', 'mandoc'),
                             ('usr/sbin/makewhatis', '../bin/mandoc')):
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
    shutil.copy2(ROOT/'bootstrap/user/clang-resource-install.sh', stage/'etc/clang-resource-install.sh')
    shutil.copy2(ROOT/'bootstrap/user/binary-tools-check.sh', stage/'etc/binary-tools-check.sh')
    shutil.copy2(ROOT/'bootstrap/user/release-stage.sh', stage/'etc/release-stage.sh')
    # The bundled Texinfo predates LoongArch. Adapt its CPU whitelist without
    # modifying the authenticated release tree.
    texinfo = Path('gnu/usr.bin/texinfo')
    config_sub = (ROOT/'upstream/openbsd-8.0'/texinfo/'config.sub').read_text()
    for old, new in (('| m32r |', '| loongarch64 | m32r |'),
                     ('| m32r-* |', '| loongarch64-* | m32r-* |')):
        if config_sub.count(old) != 1:
            raise ValueError('unexpected Texinfo config.sub CPU whitelist')
        config_sub = config_sub.replace(old, new)
    target = stage/'usr/src'/texinfo/'config.sub'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(config_sub)


def install_perl(stage, archive):
    """Import the runtime archive emitted by perl-validate.sh."""
    with tarfile.open(archive) as tar:
        members = tar.getmembers()
        names = {member.name.rstrip('/') for member in members}
        for member in members:
            name = member.name.rstrip('/')
            if re.fullmatch(r'usr/lib/libperl\.so\.[0-9]+\.[0-9]+', name):
                if not member.isfile():
                    raise ValueError('Perl shared runtime must be a regular file')
                continue
            if name != 'usr/bin/perl' and name != 'usr/libdata/perl5' and not name.startswith('usr/libdata/perl5/'):
                raise ValueError(f'unexpected Perl archive member: {member.name}')
        if 'usr/bin/perl' not in names or not any(name.endswith('/Config.pm') for name in names):
            raise ValueError('Perl archive must contain the interpreter and Config module')
        libraries = [name for name in names if re.fullmatch(r'usr/lib/libperl\.so\.[0-9]+\.[0-9]+', name)]
        if len(libraries) != 1:
            raise ValueError('Perl archive must contain exactly one shared libperl runtime')
        tar.extractall(stage, members=members, filter='data')
