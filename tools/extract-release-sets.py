#!/usr/bin/env python3
"""Extract and verify native release artifacts from a completed saved guest disk."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--image', type=Path, required=True)
parser.add_argument('--build-log', type=Path, required=True)
parser.add_argument('--output', type=Path, default=root/'build/release/8.0/loongarch64')
args = parser.parse_args()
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
manifest.replace(args.output/'SHA256')
print('Release files:', args.output)
