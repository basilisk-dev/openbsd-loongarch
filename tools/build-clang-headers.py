#!/usr/bin/env python3
"""Generate release Clang frontend headers with host bootstrap TableGen tools."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
release = root/'upstream/openbsd-8.0'
rules = release/'gnu/usr.bin/clang/include/clang'
out = root/'build/native-llvm/include/clang'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--jobs', type=int, default=8)
args = parser.parse_args()
out.mkdir(parents=True, exist_ok=True)
make = [str(root/'build/host/make/make'), '-r', '-m', str(release/'share/mk')]
env = dict(os.environ, MACHINE='loongarch64', MACHINE_ARCH='loongarch64',
           MACHINE_CPU='loongarch64', COMPILER_VERSION='clang')
query = out/'subdirs.mk'
query.write_text((rules/'Makefile').read_text().replace('.include <bsd.subdir.mk>', '')+'\nSELECTED:=${SUBDIR}\n')
directories = subprocess.check_output(make+['-f', str(query), '-V', 'SELECTED'], cwd=out, env=env, text=True).split()
count = 0
for directory in directories:
    source = rules/directory
    dest = out/directory
    dest.mkdir(parents=True, exist_ok=True)
    body = (source/'Makefile').read_text().replace('${.CURDIR}', str(source))
    generator = os.environ.get('LLVM_TBLGEN', 'llvm-tblgen') if directory == 'Options' else os.environ.get('CLANG_TBLGEN', 'clang-tblgen')
    body = re.sub(r'^TBLGEN=.*$', 'TBLGEN='+generator+' --write-if-changed', body, flags=re.M)
    rule = dest/'Makefile'
    rule.write_text(body+'\nSELECTED:=${GEN}\n')
    names = subprocess.check_output(make+['-f', str(rule), '-V', 'SELECTED'], cwd=dest, env=env, text=True).split()
    with (dest/'generate.log').open('w') as log:
        subprocess.run(make+['-f', str(rule), '-j', str(args.jobs), 'all'], cwd=dest, env=env,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    for name in names:
        # Compatibility-ID tables can legitimately contain no entries.
        if not (dest/name).is_file():
            raise SystemExit(f'missing Clang generated output: {dest/name}')
    count += len(names)
    print(f'clang/{directory}: {len(names)} generated files', flush=True)
for relative in ('Config/config.h', 'Basic/Version.inc'):
    target = out/relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(rules/relative, target)
print(f'PASS: {count} release Clang generated files and two configuration headers')
