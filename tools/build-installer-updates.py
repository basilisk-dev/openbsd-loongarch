#!/usr/bin/env python3
"""Stage release special utilities for a native installer multicall build."""
from pathlib import Path
import argparse
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--native-tools', action='store_true',
                    help='use completed native world libraries, headers and generators')
parser.add_argument('--output', type=Path, default=root / 'build/installer-updates.img')
args = parser.parse_args()
stage = root / 'build/installer-updates'
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()
source = stage / 'src'
for directory in ('bin', 'sbin', 'usr.bin', 'usr.sbin', 'lib', 'distrib'):
    shutil.copytree(root / 'upstream/openbsd-8.0' / directory,
                    source / directory, symlinks=True,
                    ignore=shutil.ignore_patterns('CVS'))
    overlay = root / 'port' / directory
    if overlay.exists():
        shutil.copytree(overlay, source / directory, symlinks=True,
                        dirs_exist_ok=True)
# Filesystem population is separate from this native utility build.
release_list = source / 'distrib/loongarch64/ramdisk/list'
with (stage / 'instbin.conf').open('w') as config:
    subprocess.run(['awk', '-f', str(source / 'distrib/miniroot/makeconf.awk'),
                    str(release_list)], stdout=config, check=True)
programs = []
for line in (stage / 'instbin.conf').read_text().splitlines():
    if line.startswith('progs '):
        programs.extend(line.split()[1:])
(stage / 'programs').write_text('\n'.join(sorted(programs)) + '\n')
if args.native_tools:
    (stage / 'native-world').write_text('Use installed native world prerequisites.\n')
else:
    (stage / 'lib').mkdir()
    for library in ('libtls', 'libssl', 'libcrypto', 'libevent'):
        shutil.copy2(root / 'build' / library / f'{library}.a', stage / 'lib')
    shutil.copytree(root / 'build/tls-include', stage / 'include', symlinks=False)
    shutil.copy2(root / 'upstream/openbsd-8.0/lib/libevent/event.h', stage / 'include')
    (stage / 'bin').mkdir()
    for program in ('m4', 'lex'):
        shutil.copy2(root / 'build/bootstrap-generators' / program / program,
                     stage / 'bin' / program)
shutil.copy2(root / 'bootstrap/user/installer-native-check.sh', stage / 'check.sh')
subprocess.run(['python3', str(root / 'tools/build-root-image.py'), '--source',
                str(stage), '--output', str(args.output),
                '--size-mib', '512'], check=True)
print(f'INSTALLER_SOURCES_OK: {len(programs)} release utility programs')
