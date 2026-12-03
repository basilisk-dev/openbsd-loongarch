#!/usr/bin/env python3
"""Export checksum-verified Xenocara sets from a stopped native build guest."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--image', type=Path, required=True, help='stopped guest /usr disk')
parser.add_argument('--byte-offset', type=int, required=True, help='filesystem offset from disklabel')
parser.add_argument('--build-log', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True, help='new export directory')
args = parser.parse_args()
if args.byte_offset < 0:
    parser.error('negative filesystem offset')
lines = args.build_log.read_text(errors='replace').splitlines()
locations = [line.removeprefix('XENOCARA_RELEASE_OK: ') for line in lines
             if line.startswith('XENOCARA_RELEASE_OK: ')]
if len(locations) != 1 or not re.fullmatch(
        r'/usr/obj/xenocara-release\.[A-Za-z0-9]+/sets', locations[0]):
    parser.error('missing or ambiguous native release location')
for marker in ('XENOCARA_RELEASE_SETS_OK: audited four archives and embedded xetc',
               'syncing disks... done', 'Attempting to power down...'):
    if not any(marker in line for line in lines):
        parser.error('incomplete native release log: ' + marker)
if any('panic:' in line or 'INSTALLED_RELEASE_FAILED' in line for line in lines):
    parser.error('native release log reports failure')
# /usr is the root of the separate data filesystem.
directory = locations[0].removeprefix('/usr')
args.output.mkdir(parents=True, exist_ok=False)


def extract(name):
    temporary = args.output/(name+'.tmp')
    with temporary.open('wb') as stream:
        subprocess.run([str(root/'build/host/ffs-cat'), str(args.image),
                        directory+'/'+name, str(args.byte_offset)],
                       stdout=stream, check=True)
    return temporary


manifest = extract('SHA256')
names = {name+'80.tgz' for name in ('xbase', 'xfont', 'xserv', 'xshare')}
digests = {}
for line in manifest.read_text().splitlines():
    match = re.fullmatch(r'SHA256 \(([^/]+)\) = ([0-9a-f]{64})', line)
    if not match or match[1] not in names or match[1] in digests:
        raise SystemExit('unexpected Xenocara checksum entry: '+line)
    digests[match[1]] = match[2]
if set(digests) != names:
    raise SystemExit('incomplete Xenocara checksum manifest')
for name, digest in digests.items():
    temporary = extract(name)
    with temporary.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    if actual != digest:
        raise SystemExit('checksum mismatch: '+name)
    subprocess.run(['gzip', '-t', str(temporary)], check=True)
# Publish final names only after all four files pass. Failed exports retain
# temporary files for diagnosis and never acquire a final SHA256 manifest.
for name in sorted(names):
    (args.output/(name+'.tmp')).replace(args.output/name)
manifest.replace(args.output/'SHA256')
print('XENOCARA_EXTRACT_OK:', args.output, 'four archives match native checksums')
