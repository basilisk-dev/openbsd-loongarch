#!/usr/bin/env python3
"""Stage release pax and its tar/cpio interfaces for archive validation."""
import io
import gzip
import tarfile
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
stage = root/'build/archive-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/utils-test-root', stage, symlinks=True)
subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'bin/pax'),
    str(root/'build/base-programs/pax/pax')], check=True)
for name in ('tar', 'cpio'):
    os.link(stage/'bin/pax', stage/'bin'/name)
subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/'usr/bin/compress'),
    str(root/'build/base-programs/compress/compress')], check=True)
for name in ('uncompress', 'zcat', 'gzip', 'gunzip', 'gzcat'):
    os.link(stage/'usr/bin/compress', stage/'usr/bin'/name)
# Independently generated POSIX archive checks interoperability, not just self-read.
with tarfile.open(stage/'etc/host-ustar.tar', 'w', format=tarfile.USTAR_FORMAT) as archive:
    payload = b'host-created POSIX archive\n'
    entry = tarfile.TarInfo('host-message')
    entry.size = len(payload)
    entry.mode = 0o640
    archive.addfile(entry, io.BytesIO(payload))
payload = bytes(range(256)) * 1024
encoded = gzip.compress(payload, mtime=0)
(stage/'etc/compression-reference').write_bytes(payload)
(stage/'etc/host-data.gz').write_bytes(encoded)
# Corrupt CRC32, retaining a syntactically complete gzip stream.
corrupt = bytearray(encoded)
corrupt[-8] ^= 1
(stage/'etc/host-bad-crc.gz').write_bytes(corrupt)
(stage/'etc/host-truncated.gz').write_bytes(encoded[:-12])
(stage/'etc/host-members.gz').write_bytes(
    gzip.compress(b'first member\n', mtime=0) + gzip.compress(b'second member\n', mtime=0))
shutil.copy2(root/'bootstrap/user/archive-check.sh', stage/'etc/archive-check.sh')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/archive-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/storage-devices.txt')))
