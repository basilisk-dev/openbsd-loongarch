#!/usr/bin/env python3
"""Stage FAT and Rock Ridge ISO media with independent patterned payloads."""
import os
import re
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
media = root/'build/filesystem-media'
if media.exists():
    shutil.rmtree(media)
(media/'iso-root').mkdir(parents=True)
data = bytes((i * 37 + i // 251) & 255 for i in range(65553))
(media/'pattern').write_bytes(data)
(media/'iso-root/A long media filename.bin').write_bytes(data)
with (media/'fat.img').open('wb') as stream:
    stream.truncate(64 * 1024 * 1024)
subprocess.run(['mkfs.vfat', '-F', '32', str(media/'fat.img')], check=True)
subprocess.run(['mcopy', '-i', str(media/'fat.img'), str(media/'pattern'),
    '::A long media filename.bin'], check=True)
subprocess.run(['genisoimage', '-quiet', '-R', '-V', 'LOONGARCH_TEST', '-o',
    str(media/'iso.img'), str(media/'iso-root')], check=True)
stage = root/'build/filesystems-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/storage-test-root', stage, symlinks=True)
for name in ('mount_msdos', 'mount_cd9660', 'umount'):
    shutil.copy2(root/'build/base-programs'/name/name, stage/'sbin'/name)
shutil.copy2(media/'pattern', stage/'etc/media-pattern')
shutil.copy2(root/'bootstrap/user/filesystems-check.sh', stage/'etc/filesystems-check.sh')
for name in ('sd1c', 'sd2c'):
    (stage/'dev'/name).touch()
manifest = media/'devices.txt'
# Unit stride is a release ABI constant, not the MD partition count.
header = (root/'upstream/openbsd-8.0/sys/sys/disklabel.h').read_text()
stride = int(re.search(r'#define\s+MAXPARTITIONSUNIT\s+(\d+)', header)[1])
raw = int(re.search(r'#define\s+RAW_PART\s+(\d+)', header)[1])
manifest.write_text((root/'build/storage-devices.txt').read_text() +
    f'dev/sd1c b 600 4 {stride + raw}\ndev/sd2c b 600 4 {2 * stride + raw}\n')
subprocess.run(['python3', 'tools/build-root-image.py', '--source', str(stage),
    '--output', 'build/filesystems-test.img'], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(manifest)))
