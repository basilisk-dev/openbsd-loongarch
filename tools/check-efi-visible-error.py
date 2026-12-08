#!/usr/bin/env python3
"""Verify an EFI loader error remains visible without powering off (KVM only)."""
import argparse
import os
from pathlib import Path
import select
import shutil
import subprocess
import tempfile
import time

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--media-template', type=Path, required=True)
parser.add_argument('--loader', type=Path, required=True)
parser.add_argument('--log', type=Path, required=True)
args = parser.parse_args()
with tempfile.TemporaryDirectory(prefix='efi-visible-error-') as directory:
    work = Path(directory)
    kernel = work / 'invalid-kernel'
    kernel.write_bytes(bytes(64))
    media = work / 'media.img'
    subprocess.run(['python3', str(root / 'tools/build-efi-kernel-media.py'),
        '--media-template', str(args.media_template), '--loader', str(args.loader),
        '--kernel', str(kernel), '--output', str(media)], check=True)
    variables = work / 'vars.fd'
    shutil.copyfile('/usr/share/qemu/edk2-loongarch64-vars.fd', variables)
    command = ['qemu-system-loongarch64', '-machine', 'virt,kernel-irqchip=off',
        '-accel', 'kvm', '-cpu', 'host', '-m', '2048', '-smp', '1',
        '-nographic', '-monitor', 'none', '-no-reboot',
        '-drive', 'if=pflash,format=raw,readonly=on,file=/usr/share/qemu/edk2-loongarch64-code.fd',
        '-drive', f'if=pflash,format=raw,file={variables}',
        '-drive', f'if=none,id=media,format=raw,readonly=on,file={media}',
        '-device', 'virtio-blk-pci,drive=media,bootindex=1', '-net', 'none']
    proc = subprocess.Popen(command, stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = bytearray()
    marker = b'EFI_LOADER_STOPPED: press a key to return to firmware'
    try:
        with args.log.open('wb', buffering=0) as log:
            deadline = time.monotonic() + 90
            while marker not in output and time.monotonic() < deadline:
                if not select.select([proc.stdout], [], [], 1)[0]:
                    if proc.poll() is not None:
                        break
                    continue
                data = os.read(proc.stdout.fileno(), 65536)
                if not data:
                    break
                output.extend(data)
                log.write(data)
            stage = b'ELF header'
            assert b'EFI_LOADER_FAILED: ' + stage in output
            assert marker in output
            assert b'EFI_KERNEL_LOADED:' not in output
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                pass
            else:
                raise AssertionError('firmware powered off instead of retaining error')
        print('EFI_VISIBLE_ERROR_OK:', stage.decode(),
            'rejected; diagnostic retained; no poweroff')
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
