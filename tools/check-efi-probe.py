#!/usr/bin/env python3
"""Boot the firmware-entry probe from a guest-created GPT/FAT disk."""
import argparse
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('qemu', nargs='?', default='qemu-system-loongarch64')
media = parser.add_mutually_exclusive_group()
media.add_argument('--media', type=Path, help='existing GPT/FAT disk containing the probe payload; copied before use')
media.add_argument('--image', type=Path, default=root/'build/gpt-newfs-result.img',
    help='saved GPT/newfs test root containing /nested.img')
parser.add_argument('--firmware-dir', type=Path, default=Path('/usr/share/qemu'))
parser.add_argument('--require-fdt', action='store_true',
    help='also require a published device tree; current EDK2 does not provide one')
args = parser.parse_args()
with tempfile.TemporaryDirectory(prefix='efi-probe-', dir=root/'build') as tmp:
    directory = Path(tmp)
    disk = directory/'disk.img'
    if args.media:
        shutil.copyfile(args.media, disk)
    else:
        with disk.open('wb') as stream:
            subprocess.run([str(root/'build/host/ffs-cat'), str(args.image), '/nested.img'],
                stdout=stream, check=True)
    with disk.open('rb') as stream:
        stream.seek(512)
        header = stream.read(512)
        assert header[:8] == b'EFI PART'
        entries = struct.unpack_from('<Q', header, 72)[0]
        stream.seek(entries * 512)
        entry = stream.read(128)
        first = struct.unpack_from('<Q', entry, 32)[0]
    subprocess.run(['mcopy', '-o', '-i', f'{disk}@@{first*512}',
        str(root/'build/efi-probe/BOOTLOONGARCH64.EFI'),
        '::/EFI/BOOT/BOOTLOONGARCH64.EFI'], check=True)
    variables = directory/'vars.fd'
    shutil.copyfile(args.firmware_dir/'edk2-loongarch64-vars.fd', variables)
    log = root/'build/efi-probe-test.log'
    command = [args.qemu, '-machine', 'virt', '-accel', 'kvm', '-cpu', 'host',
        '-m', '1024M', '-smp', '1', '-nographic', '-monitor', 'none', '-nic', 'none',
        '-no-reboot', '-drive',
        f'if=pflash,format=raw,readonly=on,file={args.firmware_dir}/edk2-loongarch64-code.fd',
        '-drive', f'if=pflash,format=raw,file={variables}',
        '-drive', f'if=none,id=disk,format=raw,file={disk}',
        '-device', 'virtio-blk-pci,drive=disk']
    with log.open('wb') as stream:
        result = subprocess.run(command, input=b'', stdout=stream,
            stderr=subprocess.STDOUT, timeout=90)
    result.check_returncode()
    console = log.read_bytes()
    for marker in (b'EFI_LOONGARCH64_OK:', b'EFI_FILE_OK:', b'EFI_MEMORY_MAP_OK:'):
        assert marker in console, 'firmware probe did not report ' + marker.decode()
    assert b'_FAILED' not in console
    if args.require_fdt:
        assert b'EFI_FDT_OK:' in console, 'firmware did not publish a usable device tree'
    elif b'EFI_FDT_OK:' not in console:
        assert b'EFI_FDT_UNAVAILABLE:' in console and b'EFI_ACPI_RSDP_OK:' in console
        print('LIMITATION: no published FDT; ACPI RSDP validated by this firmware-entry probe')
print('PASS: QEMU firmware loaded LoongArch EFI probe from GPT/FAT, '
      'verified relocation/BSS, read boot-volume data, checked the memory map and powered down')
