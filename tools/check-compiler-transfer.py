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
