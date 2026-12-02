#!/usr/bin/env python3
"""Extract and verify native release artifacts from a completed saved guest disk."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--image', type=Path, required=True)
parser.add_argument('--build-log', type=Path, required=True)
parser.add_argument('--output', type=Path, default=root/'build/release/8.0/loongarch64')
parser.add_argument('--installer-kernel', type=Path, help='validated embedded installer bsd.rd')
parser.add_argument('--installer-media', type=Path, help='validated GPT miniroot80.img')
parser.add_argument('--installer-log', type=Path, help='successful fresh installation log for this media')
args = parser.parse_args()
installer_args = (args.installer_kernel, args.installer_media, args.installer_log)
if any(installer_args) and not all(installer_args):
    parser.error('installer inclusion requires kernel, media and installation log')
if args.installer_log:
    install_log = args.installer_log.read_bytes()
    for marker in (b'\nRELEASE_INSTALL_OK\r\n', b'CONGRATULATIONS!',
                   b'syncing disks... done', b'Attempting to power down...'):
        if marker not in install_log:
            parser.error('incomplete installer log: ' + repr(marker))
    if b'panic:' in install_log or b'\nRELEASE_INSTALL_FAILED\r\n' in install_log:
        parser.error('installer log contains a failure')
log = args.build_log.read_bytes()
for marker in (b'RELEASE_SETS_OK:', b'syncing disks... done', b'Attempting to power down...'):
    if marker not in log:
        parser.error('incomplete release log: ' + marker.decode())
if b'RELEASE_SETS_FAILED:' in log or b'panic:' in log:
    parser.error('release log contains a failure')
args.output.mkdir(parents=True, exist_ok=True)

def extract(name):
    temporary = args.output/(name+'.tmp')
    with temporary.open('wb') as stream:
        subprocess.run([str(root/'build/host/ffs-cat'), str(args.image),
                        '/release/8.0/loongarch64/'+name], stdout=stream, check=True)
    return temporary

manifest = extract('SHA256')
expected_names = {'bsd', 'BOOTLOONGARCH64.EFI', 'base80.tgz', 'comp80.tgz',
                  'game80.tgz', 'man80.tgz'}
digests = {}
for line in manifest.read_text().splitlines():
    match = re.fullmatch(r'SHA256 \(([^/]+)\) = ([0-9a-f]{64})', line)
    if not match or match[1] not in expected_names or match[1] in digests:
        raise SystemExit('unexpected release checksum entry: '+line)
    digests[match[1]] = match[2]
if set(digests) != expected_names:
    raise SystemExit('release checksum list is incomplete')
for name, digest in digests.items():
    temporary = extract(name)
    with temporary.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    if actual != digest:
        raise SystemExit('checksum mismatch: '+name)
    temporary.replace(args.output/name)
    print(f'RELEASE_EXTRACT_OK: {name} {digest}', flush=True)
if args.installer_kernel:
    for source, name in ((args.installer_kernel, 'bsd.rd'),
                         (args.installer_media, 'miniroot80.img')):
        temporary = args.output/(name+'.tmp')
        shutil.copyfile(source, temporary)
        with temporary.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        temporary.replace(args.output/name)
        with manifest.open('a') as stream:
            stream.write(f'SHA256 ({name}) = {digest}\n')
        print(f'RELEASE_EXTRACT_OK: {name} {digest}', flush=True)
manifest.replace(args.output/'SHA256')
print('Release files:', args.output)
