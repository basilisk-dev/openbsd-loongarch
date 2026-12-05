#!/usr/bin/env python3
"""Promote an already accepted local release, preserving the previous directory.

This verifies artifact integrity, not runtime acceptance or signing authority.
Run only after the candidate's required acceptance jobs have completed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile


def verify(directory, version):
    names = {'bsd', 'bsd.rd', 'BOOTLOONGARCH64.EFI',
             f'miniroot{version}.img'}
    names.update(f'{name}{version}.tgz' for name in
                 ('base', 'comp', 'game', 'man', 'xbase', 'xfont', 'xserv', 'xshare'))
    digests = {}
    for line in (directory / 'SHA256').read_text().splitlines():
        match = re.fullmatch(r'SHA256 \(([^/]+)\) = ([0-9a-f]{64})', line)
        if not match or match[1] not in names or match[1] in digests:
            raise ValueError('unexpected checksum entry: ' + line)
        digests[match[1]] = match[2]
    if set(digests) != names:
        raise ValueError('incomplete release manifest')
    for name, expected in digests.items():
        artifact = directory / name
        if artifact.is_symlink() or not artifact.is_file():
            raise ValueError('not a regular release artifact: ' + str(artifact))
        with artifact.open('rb') as stream:
            actual = hashlib.file_digest(stream, 'sha256').hexdigest()
        if actual != expected:
            raise ValueError('checksum mismatch: ' + str(artifact))
    return digests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--destination', type=Path, required=True)
    parser.add_argument('--backup', type=Path, required=True)
    parser.add_argument('--record', type=Path, required=True)
    parser.add_argument('--version', required=True, help='set suffix, e.g. 80')
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.version):
        parser.error('version must be a numeric set suffix')
    source, destination, backup, record = (
        p.absolute() for p in
        (args.source, args.destination, args.backup, args.record))
    paths = (source, destination, backup, record)
    for i, left in enumerate(paths):
        for right in paths[i+1:]:
            a, b = left.resolve(), right.resolve()
            if a == b or a in b.parents or b in a.parents:
                parser.error('source, destination, backup and record must be separate paths')
    if destination.is_symlink() or not destination.is_dir():
        parser.error('destination must be an existing real directory')
    if backup.exists() or backup.is_symlink() or record.exists() or record.is_symlink():
        parser.error('backup and record must not exist')
    expected = verify(source, args.version)
    previous = verify(destination, args.version)
    backup.parent.mkdir(parents=True, exist_ok=True)
    record.parent.mkdir(parents=True, exist_ok=True)
    device = destination.parent.stat().st_dev
    if any(p.stat().st_dev != device for p in
           (destination, backup.parent, record.parent)):
        parser.error('destination, backup and record must share a filesystem')
    with tempfile.TemporaryDirectory(prefix='.release-promotion-', dir=destination.parent) as temporary:
        staged = Path(temporary) / 'release'
        staged.mkdir()
        for name in (*expected, 'SHA256'):
            shutil.copyfile(source / name, staged / name)
        # index.txt is an installer HTTP helper, not a signed artifact.
        if (source / 'index.txt').is_file():
            shutil.copyfile(source / 'index.txt', staged / 'index.txt')
        if verify(staged, args.version) != expected:
            raise ValueError('staged release changed during copy')
        evidence = dict(source=str(source), destination=str(destination),
                        backup=str(backup), sha256=expected, previous_sha256=previous,
                        scope='local artifact integrity; runtime acceptance recorded separately')
        pending = Path(temporary) / 'record.json'
        pending.write_text(json.dumps(evidence, indent=2) + '\n')
        destination.rename(backup)
        try:
            staged.rename(destination)
        except BaseException:
            backup.rename(destination)
            raise
        pending.rename(record)
    print('RELEASE_PROMOTION_OK:', destination)


if __name__ == '__main__':
    main()
