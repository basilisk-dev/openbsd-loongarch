#!/usr/bin/env python3
"""Compare current regular overlay files with a read-only FFS update image.

This audits update media, not the inherited guest source tree or build output.
Missing files may be inherited from the input disk. Generated sources and
removed overlay files require separate review.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def main():
    root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', required=True, type=Path)
    parser.add_argument('--scope', default='.',
                        help='subdirectory within port, e.g. gnu')
    parser.add_argument('--source-prefix', default='/root/usr/src',
                        help='guest path before the port-relative path; use / for kernel update media')
    args = parser.parse_args()
    prefix = Path(args.source_prefix)
    if not prefix.is_absolute() or '..' in prefix.parts:
        parser.error('source prefix must be an absolute guest path without parent traversal')
    overlay = root / 'port'
    scope = (overlay / args.scope).resolve()
    if not scope.is_relative_to(overlay) or not scope.is_dir():
        parser.error('scope must be a directory within port')
    if not args.image.is_file():
        parser.error('image must exist')
    extractor = root / 'build/host/ffs-cat'
    if not extractor.is_file():
        parser.error('build the host ffs-cat extractor first')
    report = {'image': str(args.image.resolve()), 'scope': args.scope, 'source_prefix': str(prefix),
              'matched': 0, 'changed': [], 'unreadable': [], 'symlinks': []}
    for path in sorted(scope.rglob('*')):
        relative = path.relative_to(overlay).as_posix()
        if path.is_symlink():
            report['symlinks'].append(relative)
            continue
        if not path.is_file():
            continue
        result = subprocess.run(
            [str(extractor), str(args.image), str(prefix / relative)],
            capture_output=True)
        if result.returncode:
            report['unreadable'].append({
                'path': relative,
                'error': result.stderr.decode(errors='replace').strip()})
        elif result.stdout != path.read_bytes():
            report['changed'].append({
                'path': relative,
                'payload_sha256': hashlib.sha256(result.stdout).hexdigest(),
                'current_sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        else:
            report['matched'] += 1
    print(json.dumps(report, indent=2))
    return int(bool(report['changed'] or report['unreadable'] or report['symlinks']))


if __name__ == '__main__':
    raise SystemExit(main())
