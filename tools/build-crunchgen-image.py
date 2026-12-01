#!/usr/bin/env python3
"""Exercise release crunchgen with three release utilities and an init fixture."""
import os
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
out = root / 'build/crunchgen-test'
out.mkdir(parents=True, exist_ok=True)
subprocess.run(['python3', str(root / 'tools/build-crunchgen.py')], check=True)
crunchgen = root / 'build/host/crunchgen/crunchgen'
cc = root / 'build/cross-sdk/bin/loongarch64-openbsd-clang'
names = ('echo', 'true', 'false')
objects = {name: root / f'build/base-programs/{name}/{name}.o' for name in names}
(out / 'rescue.conf').write_text('progs echo true false\n' + ''.join(
    f'special {name} objpaths {objects[name]}\n' for name in names))
subprocess.run([str(crunchgen), '-f', '-E', 'rescue.conf'], cwd=out, check=True)
# Execute the generated stub rules, then use the host cross linker for the
# relocatable links. The generated OpenBSD makefile is retained for inspection.
for name in names:
    (out / f'{name}_stub.c').unlink(missing_ok=True)
    subprocess.run([str(root / 'build/host/make/make'), '-m',
                    str(root / 'upstream/openbsd-8.0/share/mk'),
                    '-f', 'rescue.mk', 'MACHINE=loongarch64',
                    'MACHINE_ARCH=loongarch64', 'COMPILER_VERSION=clang',
                    f'{name}_stub.c'], cwd=out, check=True)
    subprocess.run([str(cc), '-Oz', '-fno-stack-protector', '-c',
                    f'{name}_stub.c', '-o', f'{name}_stub.o'], cwd=out, check=True)
    subprocess.run(['ld.lld', '-m', 'elf64loongarch', '-r', '-o', f'{name}.lo',
                    f'{name}_stub.o', str(objects[name])], cwd=out, check=True)
    subprocess.run([str(crunchgen), '-h', '-k', f'_crunched_{name}_stub',
                    f'{name}.lo'], cwd=out, check=True)
subprocess.run([str(cc), '-Oz', 'rescue.c', *[f'{n}.lo' for n in names],
                '-o', 'rescue'], cwd=out, check=True)
stage = out / 'root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root / 'build/init-test-root', stage, symlinks=True)
subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage / 'bin/rescue'),
                str(out / 'rescue')], check=True)
for name, directory in (('echo', 'bin'), ('true', 'usr/bin'), ('false', 'usr/bin')):
    target = stage / directory / name
    target.unlink()
    target.symlink_to('/bin/rescue')
with (stage / 'etc/shell-check.sh').open('a') as script:
    script.write('''
[ "$(/bin/rescue echo crunch arguments)" = 'crunch arguments' ]
/bin/rescue true
if /bin/rescue false; then exit 1; else [ "$?" -eq 1 ]; fi
if /bin/rescue unknown-command; then exit 1; else [ "$?" -eq 1 ]; fi
printf 'CRUNCHGEN_DISPATCH_OK\\n'
''')
subprocess.run(['python3', str(root / 'tools/build-root-image.py'), '--source',
                str(stage), '--output', str(out / 'init-test.img')], check=True,
               env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=
                        str(root / 'build/init-devices.txt')))
