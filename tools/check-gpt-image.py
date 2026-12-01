#!/usr/bin/env python3
"""Inspect GPT written by the guest inside the saved newfs fixture root."""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile
import uuid
import zlib
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--image', type=Path, default=root/'build/gpt-newfs-result.img')
args = parser.parse_args()
with tempfile.TemporaryFile() as stream:
    subprocess.run([str(root/'build/host/ffs-cat'), str(args.image), '/nested.img'],
        stdout=stream, check=True)
    stream.seek(0)
    data = stream.read()
assert len(data) == 128 * 1024 * 1024
sectors = len(data) // 512
assert data[510:512] == b'\x55\xaa'
assert data[450] == 0xee, 'missing protective MBR'

def header(lba):
    block = bytearray(data[lba*512:(lba+1)*512])
    assert block[:8] == b'EFI PART'
    size, checksum = struct.unpack_from('<II', block, 12)
    assert 92 <= size <= 512
    struct.pack_into('<I', block, 16, 0)
    assert zlib.crc32(block[:size]) == checksum, 'GPT header CRC'
    current, backup, first, last = struct.unpack_from('<QQQQ', block, 24)
    table_lba, count, width, crc = struct.unpack_from('<QIII', block, 72)
    assert current == lba and 1 <= backup < sectors
    assert 2 <= first <= last < sectors - 1
    assert width >= 128 and width % 8 == 0 and 0 < count <= 4096
    end = table_lba*512 + count*width
    assert 0 < table_lba < sectors and end <= len(data)
    table = data[table_lba*512:end]
    assert zlib.crc32(table) == crc, 'GPT partition array CRC'
    return backup, first, last, bytes(block[56:72]), count, width, table

primary = header(1)
backup = header(sectors - 1)
assert primary[0] == sectors - 1 and backup[0] == 1
assert primary[1:] == backup[1:], 'primary/backup GPT differ'
entries = {}
for index in range(primary[4]):
    entry = primary[6][index*primary[5]:(index+1)*primary[5]]
    if entry[:16] == bytes(16):
        continue
    kind = str(uuid.UUID(bytes_le=entry[:16]))
    first, last = struct.unpack_from('<QQ', entry, 32)
    assert primary[1] <= first <= last <= primary[2]
    assert kind not in entries
    entries[kind] = (first, last)
efi = entries['c12a7328-f81f-11d2-ba4b-00a0c93ec93b']
openbsd = entries['824cc7a0-36a8-11e3-890a-952519ad3f61']
assert len(entries) == 2
assert efi[1] - efi[0] + 1 == 131072
assert efi[1] < openbsd[0]
print('PASS: protective MBR, both GPT header/table CRCs, matching backups, '
      'EFI and OpenBSD partition bounds')

with tempfile.TemporaryDirectory(prefix='esp-check-', dir=root/'build') as tmp:
    fat = Path(tmp)/'esp.img'
    fat.write_bytes(data[efi[0]*512:(efi[1]+1)*512])
    subprocess.run(['fsck.fat', '-n', str(fat)], check=True)
    payload = Path(tmp)/'port-test.bin'
    subprocess.run(['mcopy', '-i', str(fat), '::/EFI/BOOT/port-test.bin', str(payload)], check=True)
    expected = bytes((i * 19 + i // 173) & 255 for i in range(65553))
    assert payload.read_bytes() == expected
print('PASS: host FAT consistency check and independent EFI directory payload read')

for fat_type in (12, 16):
    with tempfile.TemporaryDirectory(prefix=f'fat{fat_type}-check-', dir=root/'build') as tmp:
        fat = Path(tmp)/'fat.img'
        with fat.open('wb') as stream:
            subprocess.run([str(root/'build/host/ffs-cat'), str(args.image),
                f'/fat{fat_type}.img'], stdout=stream, check=True)
        subprocess.run(['fsck.fat', '-n', str(fat)], check=True)
        payload = Path(tmp)/'port-test.bin'
        subprocess.run(['mcopy', '-i', str(fat), '::/EFI/BOOT/port-test.bin', str(payload)], check=True)
        assert payload.read_bytes() == expected
print('PASS: FAT12 and FAT16 host consistency checks and independent payload reads')
