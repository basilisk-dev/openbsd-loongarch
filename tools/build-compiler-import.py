#!/usr/bin/env python3
"""Build checked native compiler/runtime import media for a completed world root."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS = {
    'usr/lib/libm.a', 'usr/lib/libm_p.a', 'usr/lib/libm.so.10.1',
    'usr/bin/clang', 'usr/bin/ld.lld', 'usr/lib/libcompiler_rt.a',
    'usr/lib/libc++.a', 'usr/lib/libc++_p.a', 'usr/lib/libc++.so.13.0',
    'usr/lib/libc++abi.a', 'usr/lib/libc++abi_p.a', 'usr/lib/libc++abi.so.10.0',
    'usr/libexec/ld.so', 'usr/share/relink/usr/libexec/ld.so.a',
}
FIXTURES = (
    'compiler-import.sh', 'clang-resource-install.sh', 'compiler-runtime-check.sh',
    'mesa-tls-check.sh', 'cxx-dlopen-check.sh', 'cache-sync-check.c',
    'rounding-builtin-check.c',
)


def unpack(export, stage):
    """Validate all input before staging any artifact; reject links and extras."""
    hashes = json.loads((export/'manifest.json').read_text())['files']
    if set(hashes) != ARTIFACTS or any(
            not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest)
            for digest in hashes.values()):
        raise ValueError('invalid compiler artifact manifest')
    expected = (export/'SHA256').read_text()
    with (export/'compiler-runtime.tar').open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if expected != f'SHA256 (compiler-runtime.tar) = {digest}\n':
        raise ValueError('compiler archive checksum mismatch')
    with tarfile.open(export/'compiler-runtime.tar') as archive:
        members = archive.getmembers()
        if (len(members) != len(ARTIFACTS)
                or {m.name for m in members} != ARTIFACTS
                or any(not m.isfile() for m in members)):
            raise ValueError('invalid compiler archive members')
        for member in members:
            with archive.extractfile(member) as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != hashes[member.name]:
                    raise ValueError('compiler member checksum mismatch: ' + member.name)
        for member in members:
            target = stage/'root'/member.name
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(member) as source, target.open('wb') as destination:
                shutil.copyfileobj(source, destination)
    return hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export', dest='export_dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True, help='new update image')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('output image already exists')
    (ROOT/'build').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/'build', prefix='compiler-import-') as temporary:
        stage = Path(temporary)
        hashes = unpack(args.export_dir, stage)
        for name in FIXTURES:
            shutil.copy2(ROOT/'bootstrap/user'/name, stage/name)
        (stage/'artifact-paths').write_text('\n'.join(sorted(hashes)) + '\n')
        (stage/'verify-payload.sh').write_text('#!/bin/sh\nset -eu\n' + ''.join(
            f'test "$(sha256 -q /mnt/root/{name})" = {hashes[name]}\n'
            for name in sorted(hashes)))
        (stage/'check.sh').write_text('#!/bin/sh\nset -eu\nexec /bin/sh /mnt/compiler-import.sh\n')
        size = sum(p.stat().st_size for p in stage.rglob('*') if p.is_file())
        subprocess.run(['python3', str(ROOT/'tools/build-root-image.py'),
                        '--source', str(stage), '--output', str(args.output),
                        '--size-mib', str(max(64, (size*2+(1<<20)-1)//(1<<20)))], check=True)
    print('COMPILER_IMPORT_MEDIA_OK:', args.output)


if __name__ == '__main__':
    main()
