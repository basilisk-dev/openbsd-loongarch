#!/usr/bin/env python3
"""Build the EFI ABI probe or development kernel loader."""
import argparse
from pathlib import Path
import re
import struct
import subprocess
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
mode = parser.add_mutually_exclusive_group()
mode.add_argument('--loader', action='store_true', help='build the development kernel loader instead of the ABI probe')
mode.add_argument('--debugger-launcher', action='store_true', help='build the test-only EFI -sd launcher')
boot_flags = parser.add_mutually_exclusive_group()
boot_flags.add_argument('--single-user', action='store_true', help='with --debugger-launcher, supply only -s')
boot_flags.add_argument('--boot-config', action='store_true', help='with --debugger-launcher, supply -sdc')
args = parser.parse_args()
if (args.boot_config or args.single_user) and not args.debugger_launcher:
    parser.error('boot flag selection requires --debugger-launcher')
out = root/'build'/('single-user-efi-launcher' if args.single_user else 'ddb-efi-bootconfig-launcher' if args.boot_config else 'efi-loader' if args.loader else 'ddb-efi-launcher' if args.debugger_launcher else 'efi-probe')
out.mkdir(exist_ok=True)
source = root/'port/sys/arch/loongarch64/stand/efiboot'
machine = out/'machine'
if not machine.exists():
    machine.symlink_to(root/'port/sys/arch/loongarch64/include')
flags = ['clang', '--target=loongarch64-unknown-openbsd', '-march=loongarch64',
    '-mabi=lp64d', '-mno-relax', '-mno-lsx', '-mno-lasx', '-ffreestanding',
    '-fno-stack-protector', '-fshort-wchar', '-fPIC', '-fno-builtin', '-O2',
    '-ffunction-sections', '-fdata-sections', '-fvisibility=hidden',
    '-nostdinc', '-D_STANDALONE', '-I'+str(out),
    '-I'+str(root/'upstream/openbsd-8.0/sys'),
    '-I'+str(root/'upstream/openbsd-8.0/sys/stand/efi/include'),
    '-I'+str(root/'upstream/openbsd-8.0/sys/arch/riscv64/stand/efiboot'),
    '-I'+str(root/'port/sys/stand/efi/include/loongarch64')]
if args.boot_config:
    flags.append('-DDDB_BOOT_CONFIG')
if args.single_user:
    flags.append('-DEFI_TEST_SINGLE_USER')
objects = []
entry = source/'loader.c' if args.loader else root/'bootstrap/efi'/('debugger-launch.c' if args.debugger_launcher else 'probe.c')
paths = [source/'start.S', source/'self_reloc.c', entry,
    root/'upstream/openbsd-8.0/sys/arch/riscv64/stand/efiboot/fdt.c']
paths += [root/'upstream/openbsd-8.0/sys/lib/libsa'/name for name in
    ('memcmp.c', 'memcpy.c', 'memmove.c', 'memset.c', 'strchr.c', 'strcmp.c', 'strncmp.c')]
paths += [root/'upstream/openbsd-8.0/sys/lib/libkern/strlen.c']
if args.loader:
    paths += [source/'enter.S', source/'efirng.c', source/'ffs.c']
    paths += [root/'upstream/openbsd-8.0/sys/lib/libsa'/name for name in ('ufs.c', 'ufs2.c', 'dkcksum.c')]
    paths.append(root/'upstream/openbsd-8.0/sys/lib/libkern/bzero.c')
for path in paths:
    obj = out/(path.stem+'.o')
    subprocess.run([*flags, '-c', str(path), '-o', str(obj)], check=True)
    objects.append(str(obj))
elf = out/'probe.elf'
subprocess.run(['ld.lld', '-m', 'elf64loongarch', '--no-relax', '-shared',
    '-Bsymbolic', '--gc-sections', '--pack-dyn-relocs=none', '-T', str(source/'ldscript.loongarch64'),
    *objects, '-o', str(elf)], check=True)
undefined = subprocess.check_output(['llvm-nm', '--undefined-only', str(elf)], text=True)
if undefined.strip():
    raise SystemExit('EFI executable has unresolved symbols: ' + undefined)
relocations = subprocess.check_output(['llvm-readelf', '-r', str(elf)], text=True)
types = re.findall(r'R_LARCH_[A-Z0-9_]+', relocations)
if (not types and not (args.loader or args.debugger_launcher)) or set(types) - {'R_LARCH_NONE', 'R_LARCH_RELATIVE'}:
    raise SystemExit('EFI startup supports only relative relocations: ' + relocations)
subprocess.run(['llvm-objcopy', '-O', 'binary',
    *[arg for section in ('.text', '.data', '.sdata', '.dynamic', '.dynsym', '.dynstr', '.rela.dyn', '.reloc')
      for arg in ('-j', section)], str(elf), str(out/'BOOTLOONGARCH64.EFI')], check=True)
image = (out/'BOOTLOONGARCH64.EFI').read_bytes()
assert image[:2] == b'MZ'
pe = struct.unpack_from('<I', image, 60)[0]
assert image[pe:pe+4] == b'PE\0\0'
assert struct.unpack_from('<H', image, pe+4)[0] == 0x6264
assert struct.unpack_from('<H', image, pe+24)[0] == 0x20b
assert struct.unpack_from('<H', image, pe+24+68)[0] == 10
print(out/'BOOTLOONGARCH64.EFI')
