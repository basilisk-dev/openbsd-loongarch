#!/usr/bin/env python3
"""Validate guest FAT/ISO operations and independently inspect the saved FAT."""
from pathlib import Path
import subprocess
import struct
import sys
import tempfile
root = Path(__file__).resolve().parent.parent
result = root/'build/filesystem-fat-result.img'
subprocess.run([sys.executable, str(root/'tools/check-user.py'),
    sys.argv[1] if len(sys.argv) > 1 else 'qemu-system-loongarch64',
    str(root/'build/filesystems-test.img'), '--filesystem-media',
    str(root/'build/filesystem-media'), '--save-fat-image', str(result),
    *sys.argv[2:]], check=True)
expected = (root/'build/filesystem-media/pattern').read_bytes()
with tempfile.TemporaryDirectory(prefix='fat-check-', dir=root/'build') as tmp:
    for index, name in enumerate(('persist.bin', 'subdirectory/check.bin')):
        output = Path(tmp)/str(index)
        subprocess.run(['mcopy', '-i', str(result), '::'+name, str(output)], check=True)
        assert output.read_bytes() == expected, name
# FSInfo updates must not alter the following reserved sector.
with (root/'build/filesystem-media/fat.img').open('rb') as original, result.open('rb') as saved:
    boot = original.read(512)
    sector_size = struct.unpack_from('<H', boot, 11)[0]
    fsinfo_sector = struct.unpack_from('<H', boot, 48)[0]
    offset = (fsinfo_sector + 1) * sector_size
    original.seek(offset)
    saved.seek(offset)
    assert saved.read(sector_size) == original.read(sector_size), 'sector after FSInfo changed'
subprocess.run(['fsck.fat', '-n', str(result)], check=True)
print('PASS: independent host reads match guest FAT writes; FAT consistency check passed')
