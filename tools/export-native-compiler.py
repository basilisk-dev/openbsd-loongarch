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
    'usr/lib/libm.a', 'usr/lib/libm_p.a', 'usr/lib/libm.so.10.1',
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


CLEAN_MARKERS = ('COMPILER_SELF_HOST_OK:', 'COMPILER_CLEAN_OK:',
                 'COMPILER_SELF_REBUILD_OK:')


def validate_clean_checkpoint_log(log):
    """Accept only a completed clean compiler followed by a runtime failure.

    This is not a successful build log. Qualification additionally requires an
    independently successful runtime recovery and identical compiler binaries.
    """
    lines = log.replace(b'\r', b'').decode(errors='replace').splitlines()
    stages = (*CLEAN_MARKERS[:2], 'COMPILER_BUILD_OBJECTS_OK:',
              'COMPILER_PROGRAM_OK:', 'COMPILER_CXX_PROGRAM_OK:',
              'COMPILER_ROUNDING_OK:', 'COMPILER_BUILD_FAILED:',
              'syncing disks... done', 'Attempting to power down...')
    previous = -1
    for marker in stages:
        matches = [i for i, line in enumerate(lines) if line.startswith(marker)]
        if len(matches) != 1 or matches[0] <= previous:
            raise ValueError('invalid clean checkpoint stage: ' + marker)
        previous = matches[0]
    if any(token in log for token in (b'panic:', b'splassert:',
                                     b'COMPILER_RUNTIME_BUILT:',
                                     b'COMPILER_BUILD_OK:')):
        raise ValueError('not a clean compiler with unfinished runtime')


def validate_log(log, recovery=False):
    lines = log.replace(b'\r', b'').decode(errors='replace').splitlines()
    retained = recovery and any(line.startswith('COMPILER_RETAINED_OBJECTS_OK:')
                                for line in lines)
    replacements = ({'COMPILER_BUILD_OBJECTS_OK:': 'COMPILER_RETAINED_OBJECTS_OK:',
                     'COMPILER_BUILD_OK:': 'COMPILER_VALIDATION_OK:'}
                    if retained else {})
    for marker in MARKERS:
        if recovery and marker in CLEAN_MARKERS:
            continue
        marker = replacements.get(marker, marker)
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


def validate_sources(read):
    """Pin source overlays and installed machine headers used by the build."""
    sources = {}
    for subtree in ('gnu', 'libexec/ld.so', 'lib/libm',
                    'sys/arch/loongarch64/include'):
        for source in sorted((ROOT/'port'/subtree).rglob('*')):
            if not source.is_file():
                continue
            target = '/usr/src/' + str(source.relative_to(ROOT/'port'))
            data = read(target)
            if data != source.read_bytes():
                raise ValueError('saved compiler source differs: ' + target)
            sources[target] = hashlib.sha256(data).hexdigest()
            if subtree == 'sys/arch/loongarch64/include' and source.suffix == '.h':
                for directory in ('loongarch64', 'machine'):
                    installed = '/usr/include/' + directory + '/' + source.name
                    if read(installed) != data:
                        raise ValueError('installed machine header differs: ' + installed)
                    sources[installed] = sources[target]
    return sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, required=True)
    parser.add_argument('--build-log', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True,
                        help='new export directory')
    parser.add_argument('--clean-image', type=Path,
                        help='prior clean compiler checkpoint for runtime recovery')
    parser.add_argument('--clean-build-log', type=Path,
                        help='unaltered log of that clean compiler checkpoint')
    args = parser.parse_args()
    if bool(args.clean_image) != bool(args.clean_build_log):
        parser.error('--clean-image and --clean-build-log must be supplied together')
    log = args.build_log.read_bytes()
    validate_log(log, recovery=bool(args.clean_image))
    clean_log = None
    if args.clean_image:
        clean_log = args.clean_build_log.read_bytes()
        validate_clean_checkpoint_log(clean_log)
    if not args.image.is_file():
        parser.error('completed saved image is missing')
    if args.output.exists():
        parser.error('export directory already exists')

    def read(path, image=None):
        return subprocess.check_output([
            str(ROOT/'build/host/ffs-cat'), str(image or args.image), path])

    sources = validate_sources(read)

    if args.clean_image:
        for target, digest in sources.items():
            if hashlib.sha256(read(target, args.clean_image)).hexdigest() != digest:
                raise ValueError('clean checkpoint source differs: ' + target)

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
                if args.clean_image and name in ('usr/bin/clang', 'usr/bin/ld.lld'):
                    if read(path, args.clean_image) != data:
                        raise ValueError('compiler differs from clean checkpoint: ' + name)
                member = tarfile.TarInfo(name)
                member.size = len(data)
                member.mode = 0o444 if name.endswith('.a') or '.so.' in name else 0o555
                member.uname, member.gname = 'root', 'bin'
                archive.addfile(member, io.BytesIO(data))
                manifest[name] = hashlib.sha256(data).hexdigest()
        (stage/'manifest.json').write_text(json.dumps({
            'image': str(args.image.resolve()),
            'build_log_sha256': hashlib.sha256(log).hexdigest(),
            'clean_checkpoint': ({
                'image': str(args.clean_image.resolve()),
                'log_sha256': hashlib.sha256(clean_log).hexdigest(),
                'qualification': 'clean compiler binaries identical; runtime recovered separately',
            } if args.clean_image else None),
            'files': manifest, 'sources': sources,
        }, indent=2) + '\n')
        (stage/'build.log').write_bytes(log)
        if clean_log is not None:
            (stage/'clean-checkpoint.log').write_bytes(clean_log)
        with (stage/'compiler-runtime.tar').open('rb') as stream:
            archive_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
        (stage/'SHA256').write_text(
            f'SHA256 (compiler-runtime.tar) = {archive_hash}\n')
        stage.rename(args.output)
    print('NATIVE_COMPILER_EXPORT_OK:', args.output, len(paths), 'artifacts')


if __name__ == '__main__':
    main()
