#!/usr/bin/env python3
"""Stage the release DHCP daemon for automatic network configuration tests."""
import os
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
stage = root/'build/dhcp-test-root'
if stage.exists():
    shutil.rmtree(stage)
shutil.copytree(root/'build/network-test-root', stage, symlinks=True)
for directory in ('tmp', 'var/run', 'var/db/dhcpleased', 'usr/bin', 'usr/sbin'):
    (stage/directory).mkdir(parents=True, exist_ok=True)
for directory, name in (('sbin', 'mount'), ('sbin', 'mount_ffs'), ('sbin', 'dhcpleased'), ('sbin', 'resolvd'), ('usr/sbin', 'pwd_mkdb'), ('usr/bin', 'grep')):
    subprocess.run(['llvm-strip', '--strip-debug', '-o', str(stage/directory/name),
        str(root/'build/base-programs'/name/name)], check=True)
for name in ('master.passwd', 'group'):
    shutil.copy2(root/'upstream/openbsd-8.0/etc'/name, stage/'etc'/name)
shutil.copy2(root/'bootstrap/user/network-check.sh', stage/'etc/network-check.sh')
(stage/'etc/fstab').write_text('/dev/sd0a / ffs rw 1 1\n')
(stage/'dev/sd0a').touch()
(stage/'dev/bpf').touch()
manifest = root/'build/dhcp-devices.txt'
manifest.write_text((root/'build/init-devices.txt').read_text() + 'dev/sd0a b 600 4 0\ndev/bpf c 600 23 0\n')
subprocess.run(['python3', str(root/'tools/build-root-image.py'), '--source', str(stage),
    '--output', str(root/'build/dhcp-test.img')], check=True,
    env=dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(manifest)))
