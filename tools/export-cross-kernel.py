#!/usr/bin/env python3
"""Export a cross-built candidate kernel with native randomized-relink rules.

This packages existing objects; it does not qualify a native build or release.
"""
import argparse
from pathlib import Path
import shutil
import subprocess
import tarfile

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--config', choices=('SERVICES', 'DEBUGGER', 'GENERIC', 'GENERIC.MP'), required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
if args.output.exists():
    parser.error('--output must not exist')
obj = root/'build/kernel'/args.config
names = (obj/'objects.txt').read_text().splitlines()
if not names or any(Path(name).name != name or not name.endswith('.o') for name in names):
    raise SystemExit('Invalid object inventory')
for name in ['bsd', *names]:
    if not (obj/name).is_file():
        raise SystemExit('Missing built artifact: '+name)

# A separate tree selects the native make template without mutating the host
# config overlay or pristine upstream. Keep it with the export for inspection.
args.output.mkdir(parents=True)
source = root/'build/sys'
tree = args.output.resolve()/'source'
tree.mkdir()
for path in source.iterdir():
    if path.name != 'arch':
        (tree/path.name).symlink_to(path)
(tree/'arch').mkdir()
for path in (source/'arch').iterdir():
    if path.name != 'loongarch64':
        (tree/'arch'/path.name).symlink_to(path)
(tree/'arch/loongarch64').symlink_to(root/'port/sys/arch/loongarch64')
config = args.output.resolve()/'config'
config.mkdir()
subprocess.run([str(root/'build/host/config/config'), '-s', str(tree), '-b', str(config),
                str(tree/'arch/loongarch64/conf'/args.config)], check=True)
(config/'gapdummy.c').write_text('__asm(".section .rodata,\\"a\\"");\n')
subprocess.run(['clang', '--target=loongarch64-unknown-openbsd', '-march=loongarch64',
                '-mabi=lp64d', '-ffreestanding', '-fno-pic', '-fno-pie', '-c',
                str(config/'gapdummy.c'), '-o', str(config/'gapdummy.o')], check=True)
shutil.copy2(obj/'bsd', args.output/'bsd')
with tarfile.open(args.output/'kernel.tgz', 'w:gz', compresslevel=1) as archive:
    for name in names:
        archive.add(obj/name, arcname=args.config+'/'+name)
    for path, name in ((config/'Makefile', 'Makefile'),
                       (config/'gapdummy.o', 'gapdummy.o'),
                       (root/'port/sys/arch/loongarch64/conf/kern.ldscript', 'ld.script'),
                       (source/'conf/makegap.sh', 'makegap.sh')):
        archive.add(path.resolve(), arcname=args.config+'/'+name)
print(f'Cross-built {args.config} export: {args.output}; native relink remains untested')
