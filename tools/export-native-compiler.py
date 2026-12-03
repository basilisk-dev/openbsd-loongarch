#!/usr/bin/env python3
"""Export a qualified native compiler and its matching runtime for world builds.

Read only a completed, shut-down compiler checkpoint. This does not install
anything into the world image or replace its native prerequisite utilities.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = (
    'usr/lib/libcompiler_rt.a', 'usr/lib/libc++.a', 'usr/lib/libc++_p.a',
    'usr/lib/libc++.so.13.0', 'usr/lib/libc++abi.a', 'usr/lib/libc++abi_p.a',
    'usr/lib/libc++abi.so.10.0', 'usr/libexec/ld.so',
    'usr/share/relink/usr/libexec/ld.so.a',
)
MARKERS = (
    'COMPILER_SELF_HOST_OK:', 'COMPILER_CLEAN_OK:',
    'COMPILER_BUILD_OBJECTS_OK:', 'COMPILER_PROGRAM_OK:',
    'COMPILER_CXX_PROGRAM_OK:', 'COMPILER_ROUNDING_OK:',
    'MESA_TLS_OK:', 'CXX_DLOPEN_OK:', 'CXX_LINKED_OK:', 'CACHE_SYNC_OK:',
    'COMPILER_RUNTIME_BUILT:', 'COMPILER_RUNTIME_OK:',
    'COMPILER_BUILD_OK:', 'COMPILER_SELF_REBUILD_OK:',
    'syncing disks... done', 'Attempting to power down...',
)


def validate_log(log):
    lines = log.replace(b'\r', b'').decode(errors='replace').splitlines()
    for marker in MARKERS:
        if not any(line.startswith(marker) for line in lines):
            raise ValueError('missing completed build stage: ' + marker)
    if any(token in log for token in
           (b'COMPILER_BUILD_FAILED:', b'panic:', b'splassert:')):
        raise ValueError('compiler log contains a failure')


def validate_binary(name, data):
    if name.endswith('.a'):
        if not data.startswith(b'!<arch>\n') or len(data) <= 8:
            raise ValueError('missing or empty archive: ' + name)
    elif (len(data) < 64 or data[:7] != b'\x7fELF\x02\x01\x01'
          or struct.unpack_from('<H', data, 18)[0] != 258
          or struct.unpack_from('<H', data, 16)[0] not in (2, 3)):
        raise ValueError('not a LoongArch ELF executable/shared object: ' + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, required=True)
    parser.add_argument('--build-log', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True,
                        help='new export directory')
    args = parser.parse_args()
    log = args.build_log.read_bytes()
    validate_log(log)
    if not args.image.is_file():
        parser.error('completed saved image is missing')
    if args.output.exists():
        parser.error('export directory already exists')

    def read(path):
        return subprocess.check_output([
            str(ROOT/'build/host/ffs-cat'), str(args.image), path])

    sources = {}
    for subtree in ('gnu', 'libexec/ld.so'):
        for source in sorted((ROOT/'port'/subtree).rglob('*')):
            if not source.is_file():
                continue
            target = '/usr/src/' + str(source.relative_to(ROOT/'port'))
            data = read(target)
            if data != source.read_bytes():
                raise ValueError('saved compiler source differs: ' + target)
            sources[target] = hashlib.sha256(data).hexdigest()
    driver = ROOT/'build/native-llvm/libclangDriver/Clang.cpp'
    target = '/usr/src/gnu/llvm/clang/lib/Driver/ToolChains/Clang.cpp'
    data = read(target)
    if data != driver.read_bytes():
        raise ValueError('saved generated Clang driver differs')
    sources[target] = hashlib.sha256(data).hexdigest()

    paths = {
        'usr/bin/clang': '/usr/obj/gnu/usr.bin/clang/clang/clang',
        'usr/bin/ld.lld': '/usr/obj/gnu/usr.bin/clang/lld/ld.lld',
        **{name: '/' + name for name in RUNTIME},
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent,
                                     prefix='.compiler-export-') as temporary:
        stage = Path(temporary)
        manifest = {}
        with tarfile.open(stage/'compiler-runtime.tar', 'w') as archive:
            for name, path in paths.items():
                data = read(path)
                validate_binary(name, data)
                member = tarfile.TarInfo(name)
                member.size = len(data)
                member.mode = 0o444 if name.endswith('.a') or '.so.' in name else 0o555
                member.uname, member.gname = 'root', 'bin'
                archive.addfile(member, io.BytesIO(data))
                manifest[name] = hashlib.sha256(data).hexdigest()
        (stage/'manifest.json').write_text(json.dumps({
            'image': str(args.image.resolve()),
            'build_log_sha256': hashlib.sha256(log).hexdigest(),
            'files': manifest, 'sources': sources,
        }, indent=2) + '\n')
        with (stage/'compiler-runtime.tar').open('rb') as stream:
            archive_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
        (stage/'SHA256').write_text(
            f'SHA256 (compiler-runtime.tar) = {archive_hash}\n')
        stage.rename(args.output)
    print('NATIVE_COMPILER_EXPORT_OK:', args.output, len(paths), 'artifacts')


if __name__ == '__main__':
    main()
