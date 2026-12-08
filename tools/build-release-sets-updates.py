#!/usr/bin/env python3
"""Prepare installation archive generation for a successfully staged guest disk."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--stage-log', type=Path, required=True)
parser.add_argument('--kernel-export', type=Path, help='validated matching bsd and kernel.tgz export')
parser.add_argument('--headers', type=Path, help='architecture headers matching the refreshed kernel')
parser.add_argument('--loader', type=Path, help='validated native EFI loader to include in base')
parser.add_argument('--output', type=Path, default=root/'build/release-sets-updates.img')
args = parser.parse_args()
if bool(args.kernel_export) != bool(args.loader):
    parser.error("refresh requires both --kernel-export and --loader")
if args.headers and not args.kernel_export:
    parser.error("--headers requires a refreshed kernel and loader")
if args.kernel_export:
    # The exporter writes this manifest only after both matching artifacts
    # have been produced. Validate before replacing any staging directory.
    try:
        hashes = {}
        for line in (args.kernel_export/'SHA256').read_text().splitlines():
            match = re.fullmatch(r'SHA256 \((bsd|kernel\.tgz)\) = ([0-9a-f]{64})', line)
            if not match or match[1] in hashes:
                raise ValueError('invalid or duplicate kernel export checksum entry')
            hashes[match[1]] = match[2]
        if set(hashes) != {'bsd', 'kernel.tgz'}:
            raise ValueError('kernel export manifest must cover bsd and kernel.tgz')
        for name, expected in hashes.items():
            digest = hashlib.sha256()
            with (args.kernel_export/name).open('rb') as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(chunk)
            if digest.hexdigest() != expected:
                raise ValueError('kernel export checksum mismatch: '+name)
    except (OSError, UnicodeError, ValueError) as error:
        parser.error(str(error))
log = args.stage_log.read_bytes()
for marker in (b'RELEASE_KERNEL_RELINK_OK:', b'RELEASE_STAGE_OK:',
               b'syncing disks... done', b'Attempting to power down...'):
    if marker not in log:
        parser.error('release stage log is missing ' + marker.decode())
if b'RELEASE_STAGE_FAILED:' in log or b'panic:' in log:
    parser.error('release stage log contains a failure')
stage = root/'build/release-sets-updates'
if stage.exists():
    shutil.rmtree(stage)
stage.mkdir()
shutil.copy2(root/'bootstrap/user/release-sets.sh', stage/'release-sets.sh')
prepare = ''
if args.kernel_export:
    shutil.copy2(args.kernel_export/'bsd', stage/'bsd')
    shutil.copy2(args.kernel_export/'kernel.tgz', stage/'kernel.tgz')
    shutil.copy2(args.loader, stage/'BOOTLOONGARCH64.EFI')
    prepare = '''install -m 700 /mnt/bsd /bsd.release
install -m 644 /mnt/kernel.tgz /release-dest/usr/share/relink/kernel.tgz
install -m 555 /mnt/BOOTLOONGARCH64.EFI /usr/mdec/BOOTLOONGARCH64.EFI
install -m 555 /mnt/BOOTLOONGARCH64.EFI /release-dest/usr/mdec/BOOTLOONGARCH64.EFI
'''
if args.headers:
    shutil.copytree(args.headers, stage/'headers')
    shutil.copy2(root/'port/distrib/sets/lists/comp/md.loongarch64', stage/'comp-md')
    prepare += '''for header in /mnt/headers/*.h; do
    install -m 444 "$header" "/release-dest/usr/include/loongarch64/${header##*/}"
done
install -m 644 /mnt/comp-md /usr/src/distrib/sets/lists/comp/md.loongarch64
'''
(stage/'check.sh').write_text('#!/bin/sh\nset -eu\n' + prepare +
                             'exec /bin/sh /mnt/release-sets.sh\n')
# Expanded kernels and their relink objects can exceed the old 64 MiB disk.
size = sum(p.stat().st_size for p in stage.rglob('*')
           if p.is_file() and not p.is_symlink())
size_mib = max(64, (size * 2 + (1 << 20) - 1) // (1 << 20))
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
                '--output', str(args.output), '--size-mib', str(size_mib)], check=True)
