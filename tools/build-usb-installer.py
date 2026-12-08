#!/usr/bin/env python3
"""Build a GPT/FAT32 USB image with an EFI installer and all local release sets.

This writes a new regular image file, never a physical device. It does not
qualify a release: boot and installation tests must use the resulting image.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import uuid
import zlib

FILES = ('bsd', 'BOOTLOONGARCH64.EFI', 'bsd.rd', 'miniroot80.img',
         'base80.tgz', 'comp80.tgz', 'game80.tgz', 'man80.tgz',
         'xbase80.tgz', 'xfont80.tgz', 'xserv80.tgz', 'xshare80.tgz')
SECTOR = 512
FIRST = 2048
ENTRIES = 128
WIDTH = 128
TABLE_SECTORS = ENTRIES * WIDTH // SECTOR
ESP = uuid.UUID('c12a7328-f81f-11d2-ba4b-00a0c93ec93b').bytes_le


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def header(current, backup, last, disk_guid, table_lba, table_crc):
    data = bytearray(SECTOR)
    struct.pack_into('<8sIIIIQQQQ16sQIII', data, 0, b'EFI PART', 0x10000,
                     92, 0, 0, current, backup, FIRST, last, disk_guid,
                     table_lba, ENTRIES, WIDTH, table_crc)
    struct.pack_into('<I', data, 16, zlib.crc32(data[:92]))
    return data


def verify_gpt(path, sectors):
    with path.open('rb') as stream:
        assert stream.read(SECTOR)[510:] == b'\x55\xaa'
        tables = []
        for current, other in ((1, sectors-1), (sectors-1, 1)):
            stream.seek(current*SECTOR)
            block = bytearray(stream.read(SECTOR))
            assert block[:8] == b'EFI PART'
            saved = struct.unpack_from('<I', block, 16)[0]
            struct.pack_into('<I', block, 16, 0)
            assert zlib.crc32(block[:92]) == saved
            assert struct.unpack_from('<QQ', block, 24) == (current, other)
            lba, count, width, crc = struct.unpack_from('<QIII', block, 72)
            stream.seek(lba*SECTOR)
            table = stream.read(count*width)
            assert zlib.crc32(table) == crc
            tables.append(table)
        assert tables[0] == tables[1] and tables[0][:16] == ESP
        start, end = struct.unpack_from('<QQ', tables[0], 32)
        assert start == FIRST and end == sectors-TABLE_SECTORS-2


def fat_digest(image, name):
    proc = subprocess.Popen(['mtype', '-i', image, name], stdout=subprocess.PIPE)
    try:
        result = hashlib.file_digest(proc.stdout, 'sha256').hexdigest()
        if proc.wait() != 0:
            raise RuntimeError('FAT readback failed: '+name)
        return result
    finally:
        proc.stdout.close()
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', type=Path, required=True,
                        help='directory containing 8.0/loongarch64 files and SHA256')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--size-mib', type=int, default=2048)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        parser.error('output already exists; choose a new image path')
    if args.size_mib < 1024 or args.size_mib > 1048576:
        parser.error('size must be between 1024 and 1048576 MiB')
    expected = {}
    for line in (args.release/'SHA256').read_text().splitlines():
        match = re.fullmatch(r'SHA256 \(([A-Za-z0-9_.-]+)\) = ([0-9a-f]{64})', line)
        if not match or match[1] in expected:
            parser.error('invalid or duplicate SHA256 entry')
        expected[match[1]] = match[2]
    total = 0
    for name in FILES:
        path = args.release/name
        if name not in expected or not path.is_file() or digest(path) != expected[name]:
            parser.error('missing or mismatched release artifact: '+name)
        size = path.stat().st_size
        if size >= 1 << 32:
            parser.error('artifact exceeds FAT32 file limit: '+name)
        total += size
    total += (args.release/'bsd.rd').stat().st_size
    if total * 1.2 + 64*1024*1024 > args.size_mib*1024*1024:
        parser.error('image has insufficient room for release files and FAT overhead')
    sectors = args.size_mib * 2048
    last = sectors-TABLE_SECTORS-2
    table = bytearray(ENTRIES*WIDTH)
    struct.pack_into('<16s16sQQQ', table, 0, ESP, uuid.uuid4().bytes_le, FIRST, last, 0)
    label = 'OpenBSD installer'.encode('utf-16-le')
    table[56:56+len(label)] = label
    guid = uuid.uuid4().bytes_le
    crc = zlib.crc32(table)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation also refuses devices and concurrent output replacement.
    with args.output.open('xb') as image:
        image.truncate(sectors*SECTOR)
        mbr = bytearray(SECTOR)
        struct.pack_into('<B3sB3sII', mbr, 446, 0, b'\0\2\0', 0xee,
                         b'\xff\xff\xff', 1, min(sectors-1, 0xffffffff))
        mbr[510:] = b'\x55\xaa'
        image.write(mbr)
        image.write(header(1,sectors-1,last,guid,2,crc))
        image.write(table)
        image.seek((sectors-1-TABLE_SECTORS)*SECTOR)
        image.write(table)
        image.write(header(sectors-1,1,last,guid,sectors-1-TABLE_SECTORS,crc))
    fat = f'{args.output.resolve()}@@{FIRST*SECTOR}'
    subprocess.run(['mformat','-i',fat,'-F','-T',str(last-FIRST+1),
                    '-H',str(FIRST),'-v','OPENBSD80','::'],check=True)
    for directory in ('::/EFI','::/EFI/BOOT','::/8.0','::/8.0/loongarch64'):
        subprocess.run(['mmd','-i',fat,directory],check=True)
    copies = [(args.release/name, '::/8.0/loongarch64/'+name) for name in FILES]
    copies += [(args.release/'SHA256','::/8.0/loongarch64/SHA256'),
               (args.release/'BOOTLOONGARCH64.EFI','::/EFI/BOOT/BOOTLOONGARCH64.EFI'),
               (args.release/'bsd.rd','::/bsd.elf')]
    for source, destination in copies:
        subprocess.run(['mcopy','-i',fat,str(source),destination],check=True)
        if fat_digest(fat,destination) != expected.get(source.name, digest(source)):
            raise RuntimeError('FAT content mismatch: '+destination)
    with tempfile.TemporaryDirectory(prefix='usb-installer-index-') as tmp:
        index = Path(tmp)/'index.txt'
        index.write_text(''.join('0 '+name+'\n' for name in FILES))
        subprocess.run(['mcopy','-i',fat,str(index),'::/8.0/loongarch64/index.txt'],check=True)
        assert fat_digest(fat,'::/8.0/loongarch64/index.txt') == digest(index)
    verify_gpt(args.output,sectors)
    manifest = {'scope':'image construction and byte readback; runtime qualification separate',
                'release':str(args.release.resolve()),'image':str(args.output.resolve()),
                'size':args.output.stat().st_size,'sha256':digest(args.output),
                'release_hashes':{name:expected[name] for name in FILES},
                'sets_path':'8.0/loongarch64','fat_start_sector':FIRST}
    args.output.with_suffix(args.output.suffix+'.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('USB_INSTALLER_IMAGE_OK:',args.output,'GPT and all FAT contents verified')


if __name__ == '__main__':
    main()
