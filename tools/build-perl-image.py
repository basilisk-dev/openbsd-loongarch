#!/usr/bin/env python3
"""Stage release Perl for a native bootstrap using target system headers."""
import os
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/perl-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/bootstrap-tools-test-root', stage, symlinks=True)
source = stage/'usr/src/gnu/usr.bin/perl'
shutil.copytree(root/'upstream/openbsd-8.0/gnu/usr.bin/perl', source,
    ignore=shutil.ignore_patterns('CVS'))
for name in ('yacc', 'tsort', 'awk', 'sort', 'nm'):
    shutil.copytree(root/'upstream/openbsd-8.0/usr.bin'/name,
        stage/'usr/src/usr.bin'/name, ignore=shutil.ignore_patterns('CVS'),
        dirs_exist_ok=True)
shutil.copy2(root/'build/base-programs/pax/pax', stage/'usr/bin/pax')
# Break the interpreter dependency using host Perl and the TARGET headers.
# Preserve the release script; only its hard-coded include root is adapted.
body = (source/'gen_syscall_emulator.pl').read_text()
needle = "my $includes = '/usr/include';"
if body.count(needle) != 1:
    raise SystemExit('unexpected syscall generator include-root declaration')
body = body.replace(needle, 'my $includes = shift @ARGV;')
generator = root/'build/perl-bootstrap-syscalls.pl'
generator.write_text(body)
with (source/'syscall_emulator.c').open('w') as output:
    subprocess.run(['perl', str(generator), str(stage/'usr/include')],
        stdout=output, check=True)
(stage/'etc/perl-mk.conf').write_text('BUILDUSER=root\nWOBJGROUP=wheel\n')
for script in ('perl-check.sh', 'perl-validate.sh'):
    shutil.copy2(root/'bootstrap/user'/script, stage/'etc'/script)
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/perl-test.img', '--size-mib', '4096'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
