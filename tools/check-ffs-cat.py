#!/usr/bin/env python3
"""Check FFS1/FFS2 extraction against known files, including double-indirect blocks."""
from pathlib import Path
import subprocess
import tempfile
root = Path(__file__).resolve().parent.parent
extractor = root/'build/host/ffs-cat'
with tempfile.TemporaryDirectory(prefix='ffs-cat-', dir=root/'build') as tmp:
    work = Path(tmp)
    source = work/'root'
    (source/'nested').mkdir(parents=True)
    files = {
        'empty': b'',
        'nested/small': b'OpenBSD/loongarch64\n',
        'nested/' + 'long-name-' * 20: bytes(range(256)) * 20481,
    }
    for name, data in files.items():
        (source/name).write_bytes(data)
    (source/'link').symlink_to('nested/small')
    for version in (1, 2):
        disk = work/f'root{version}.img'
        subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(source),
            '--output', str(disk), '--size-mib', '32', '--ffs-version', str(version)], check=True, stdout=subprocess.DEVNULL)
        for name, data in files.items():
            result = subprocess.run([str(extractor), str(disk), '/' + name],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            assert result.stdout == data, name
        for path in ('/absent', '/nested', '/link', '/link/child'):
            result = subprocess.run([str(extractor), str(disk), path], capture_output=True)
            assert result.returncode != 0, path
        truncated = work/'truncated.img'
        truncated.write_bytes(disk.read_bytes()[:1024])
        result = subprocess.run([str(extractor), str(truncated), '/empty'], capture_output=True)
        assert result.returncode != 0
print('PASS: FFS1/FFS2 empty/direct/double-indirect extraction, nested paths and invalid requests')
