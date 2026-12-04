#!/usr/bin/env python3
"""Extract /bsd from an inactive 512-byte-sector GPT/OpenBSD installed disk.

Use only after its guest and any host disk copy have completed. This reads the
actual relinked kernel, whose addresses can differ from the original export.
"""
import argparse
import functools
import hashlib
import operator
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib

ROOT = Path(__file__).resolve().parent.parent
OPENBSD_GUID = bytes.fromhex('a0c74c82a836e311890a952519ad3f61')


def root_offset(disk):
    length = disk.stat().st_size
    if length % 512 or length < 4*512:
        raise ValueError('invalid disk size')
    with disk.open('rb') as stream:
        stream.seek(512)
        header = bytearray(stream.read(512))
        if header[:8] != b'EFI PART':
            raise ValueError('missing GPT header')
        size, checksum = struct.unpack_from('<II', header, 12)
        if not 92 <= size <= 512 or struct.unpack_from('<Q', header, 24)[0] != 1:
            raise ValueError('unsupported GPT header')
        struct.pack_into('<I', header, 16, 0)
        if zlib.crc32(header[:size]) != checksum:
            raise ValueError('GPT header checksum mismatch')
        table, count, entry_size, table_crc = struct.unpack_from('<QIII', header, 72)
        if (table < 2 or not 1 <= count <= 4096 or
                not 128 <= entry_size <= 1024 or entry_size % 8 or
                table*512 + count*entry_size > length):
            raise ValueError('invalid GPT entry bounds')
        stream.seek(table*512)
        entries = stream.read(count*entry_size)
        if zlib.crc32(entries) != table_crc:
            raise ValueError('GPT entry checksum mismatch')
        partitions = [entries[i:i+entry_size] for i in range(0, len(entries), entry_size)
                      if entries[i:i+16] == OPENBSD_GUID]
        if len(partitions) != 1:
            raise ValueError('expected one OpenBSD GPT partition')
        start, end = struct.unpack_from('<QQ', partitions[0], 32)
        if not 2 <= start < end < length//512:
            raise ValueError('invalid OpenBSD partition bounds')
        stream.seek((start+1)*512)
        label = stream.read(512)
        if (struct.unpack_from('<I', label, 0)[0] != 0x82564557 or
                struct.unpack_from('<I', label, 132)[0] != 0x82564557 or
                struct.unpack_from('<I', label, 40)[0] != 512 or
                struct.unpack_from('<H', label, 114)[0] != 1):
            raise ValueError('unsupported OpenBSD disklabel')
        n = struct.unpack_from('<H', label, 138)[0]
        if not 1 <= n <= 16:
            raise ValueError('unsupported disklabel partition count')
        size = 148+16*n
        if functools.reduce(operator.xor, struct.unpack('<'+'H'*(size//2), label[:size])):
            raise ValueError('disklabel checksum mismatch')
        blocks, offset, offset_hi, blocks_hi, kind = struct.unpack_from('<IIHHB', label, 148)
        offset |= offset_hi << 32
        blocks |= blocks_hi << 32
        if kind != 7 or blocks == 0 or not start <= offset < offset+blocks <= end+1:
            raise ValueError('root partition is not bounded FFS')
    return offset*512


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--disk', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('output must not already exist')
    try:
        offset = root_offset(args.disk)
    except (OSError, ValueError, struct.error) as error:
        parser.error(str(error))
    with tempfile.TemporaryDirectory(prefix='installed-kernel-', dir=args.output.parent) as directory:
        candidate = Path(directory)/'bsd'
        with candidate.open('wb') as stream:
            subprocess.run([str(ROOT/'build/host/ffs-cat'), str(args.disk), '/bsd', str(offset)],
                           stdout=stream, check=True)
        with candidate.open('rb') as stream:
            header = stream.read(64)
            if (len(header) != 64 or header[:7] != b'\x7fELF\x02\x01\x01' or
                    struct.unpack_from('<HH', header, 16) != (2, 258)):
                parser.error('installed /bsd is not a LoongArch ELF executable')
            stream.seek(0)
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        candidate.replace(args.output)
    print(f'INSTALLED_KERNEL_EXTRACT_OK: {args.output}; root offset {offset}; SHA256 {digest}')


if __name__ == '__main__':
    main()
