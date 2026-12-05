#!/usr/bin/env python3
"""Host checks of compiler transfer validation; does not qualify native binaries."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT/(name+'.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


exporter = load('export-native-compiler')
importer = load('build-compiler-import')
# Use actual overlay contents to check source and installed-header provenance.
source_files = {}
for subtree in ('gnu', 'libexec/ld.so', 'lib/libm', 'sys/arch/loongarch64/include'):
    for source in (ROOT.parent/'port'/subtree).rglob('*'):
        if source.is_file():
            source_files['/usr/src/' + str(source.relative_to(ROOT.parent/'port'))] = source.read_bytes()
            if subtree == 'sys/arch/loongarch64/include' and source.suffix == '.h':
                for directory in ('loongarch64', 'machine'):
                    source_files['/usr/include/' + directory + '/' + source.name] = source.read_bytes()
source_hashes = exporter.validate_sources(source_files.__getitem__)
for target in ('/usr/src/lib/libm/Makefile', '/usr/include/loongarch64/asm.h',
               '/usr/include/machine/asm.h',
               '/usr/src/gnu/llvm/clang/lib/Driver/ToolChains/Clang.cpp'):
    assert target in source_hashes
    original = source_files[target]
    source_files[target] += b'\n/* stale */\n'
    try:
        exporter.validate_sources(source_files.__getitem__)
    except ValueError:
        pass
    else:
        raise AssertionError('accepted mismatched build input: ' + target)
    source_files[target] = original

good_log = '\n'.join(exporter.MARKERS).encode()
exporter.validate_log(good_log)
for marker in exporter.MARKERS:
    try:
        exporter.validate_log(good_log.replace(marker.encode(), b''))
    except ValueError:
        pass
    else:
        raise AssertionError('accepted missing stage: ' + marker)
for marker in (b'panic:', b'splassert:', b'COMPILER_BUILD_FAILED:'):
    try:
        exporter.validate_log(good_log + b'\n' + marker)
    except ValueError:
        pass
    else:
        raise AssertionError('accepted failure: ' + repr(marker))
# A recovery must pass every runtime gate; the clean checkpoint remains a
# failed run, accepted only as evidence of its earlier completed compiler.
recovery_log = b'\n'.join(marker.encode() for marker in exporter.MARKERS
                          if marker not in exporter.CLEAN_MARKERS)
exporter.validate_log(recovery_log, recovery=True)
for marker in exporter.MARKERS:
    if marker in exporter.CLEAN_MARKERS:
        continue
    try:
        exporter.validate_log(recovery_log.replace(marker.encode(), b''), recovery=True)
    except ValueError:
        pass
    else:
        raise AssertionError('recovery accepted missing stage: ' + marker)
retained_log = recovery_log.replace(b'COMPILER_BUILD_OBJECTS_OK:',
                                     b'COMPILER_RETAINED_OBJECTS_OK:').replace(
                                         b'COMPILER_BUILD_OK:', b'COMPILER_VALIDATION_OK:')
exporter.validate_log(retained_log, recovery=True)
for invalid in (retained_log.replace(b'COMPILER_VALIDATION_OK:', b''),
                retained_log + b'\nCOMPILER_BUILD_FAILED: 1'):
    try:
        exporter.validate_log(invalid, recovery=True)
    except ValueError:
        pass
    else:
        raise AssertionError('accepted incomplete retained validation')
try:
    exporter.validate_log(retained_log)
except ValueError:
    pass
else:
    raise AssertionError('retained validation accepted without clean provenance')
clean_stages = [*exporter.CLEAN_MARKERS[:2], 'COMPILER_BUILD_OBJECTS_OK:',
                'COMPILER_PROGRAM_OK:', 'COMPILER_CXX_PROGRAM_OK:',
                'COMPILER_ROUNDING_OK:', 'COMPILER_BUILD_FAILED: 2',
                'syncing disks... done', 'Attempting to power down...']
clean_log = '\n'.join(clean_stages).encode()
exporter.validate_clean_checkpoint_log(clean_log)
invalid = [clean_log.replace(stage.encode(), b'') for stage in clean_stages]
invalid += [clean_log + b'\npanic:', clean_log + b'\nCOMPILER_BUILD_OK:',
            clean_log + b'\nCOMPILER_CLEAN_OK:',
            clean_log.replace(b'COMPILER_CLEAN_OK:', b'COMPILER_PROGRAM_OK:', 1)]
for log in invalid:
    try:
        exporter.validate_clean_checkpoint_log(log)
    except ValueError:
        pass
    else:
        raise AssertionError('accepted invalid clean checkpoint log')
try:
    exporter.validate_log(recovery_log + b'\nCOMPILER_BUILD_FAILED: 2', recovery=True)
except ValueError:
    pass
else:
    raise AssertionError('accepted failed recovery')

elf = bytearray(64)
elf[:7] = b'\x7fELF\x02\x01\x01'
struct.pack_into('<HH', elf, 16, 3, 258)
exporter.validate_binary('clang', elf)
struct.pack_into('<H', elf, 18, 62)
for name, data in [('clang', elf), ('clang', b''), ('lib.a', b'!<arch>\n')]:
    try:
        exporter.validate_binary(name, data)
    except ValueError:
        pass
    else:
        raise AssertionError('accepted invalid artifact: ' + name)

with tempfile.TemporaryDirectory(prefix='compiler-transfer-test-') as temporary:
    work = Path(temporary)
    export = work/'export'
    export.mkdir()
    paths = sorted(importer.ARTIFACTS)
    hashes = {name: hashlib.sha256(name.encode()).hexdigest() for name in paths}

    def write_archive(case):
        with tarfile.open(export/'compiler-runtime.tar', 'w') as archive:
            names = paths + ([paths[0]] if case == 'duplicate' else [])
            for index, name in enumerate(names):
                member = tarfile.TarInfo('../escape' if case == 'traversal' and index == 0 else name)
                data = name.encode() + (b'changed' if case == 'member-digest' and index == 0 else b'')
                member.size = len(data)
                if case == 'symlink' and index == 0:
                    member.type = tarfile.SYMTYPE
                    member.linkname = '/etc/passwd'
                    member.size = 0
                archive.addfile(member, io.BytesIO(data))
        digest = hashlib.sha256((export/'compiler-runtime.tar').read_bytes()).hexdigest()
        (export/'SHA256').write_text(f'SHA256 (compiler-runtime.tar) = {digest}\n')
        manifest = dict(hashes)
        if case == 'missing-manifest':
            del manifest[paths[0]]
        (export/'manifest.json').write_text(json.dumps({'files': manifest}))
        if case == 'archive-digest':
            with (export/'compiler-runtime.tar').open('ab') as stream:
                stream.write(b'changed')

    for case in ('duplicate', 'traversal', 'symlink', 'member-digest',
                 'missing-manifest', 'archive-digest'):
        write_archive(case)
        stage = work/case
        stage.mkdir()
        try:
            importer.unpack(export, stage)
        except ValueError:
            pass
        else:
            raise AssertionError('accepted invalid export: ' + case)
        assert not list(stage.iterdir()), 'modified staging before rejection'
    write_archive('valid')
    stage = work/'valid'
    assert importer.unpack(export, stage) == hashes
    for name in paths:
        assert (stage/'root'/name).read_bytes() == name.encode()
print('COMPILER_TRANSFER_HOST_OK: build gates, ELF checks, archive integrity and member restrictions')
