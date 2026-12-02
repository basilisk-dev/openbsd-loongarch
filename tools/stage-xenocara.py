#!/usr/bin/env python3
"""Stage LoongArch Xenocara adaptations without changing release sources."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / 'upstream/xenocara-8.0'
FILES = ('xserver/configure.ac', 'xserver/configure',
         'xserver/hw/xfree86/os-support/bsd/Makefile.am',
         'xserver/hw/xfree86/os-support/bsd/Makefile.in')


def adaptations():
    outputs = {}
    inputs = {}
    for name in FILES:
        original = (SOURCE/name).read_bytes()
        text = original.decode()
        if 'ARM64_VIDEO' not in text:
            raise RuntimeError(f'{name}: missing release backend selection')
        text = text.replace('ARM64_VIDEO', 'GENERIC64_VIDEO')
        text = text.replace('arm64_video', 'generic64_video')
        if name in ('xserver/configure.ac', 'xserver/configure'):
            needle = '  aarch64*)\n'
            if text.count(needle) != 1:
                raise RuntimeError(f'{name}: unexpected architecture selector')
            text = text.replace(needle, '  aarch64*|loongarch64*)\n')
        outputs[name] = text.encode()
        inputs[name] = hashlib.sha256(original).hexdigest()
    name = 'xserver/hw/xfree86/common/compiler.h'
    original = (SOURCE/name).read_bytes()
    text = original.decode()
    needle = '#elif defined __mips__\n'
    if text.count(needle) != 1:
        raise RuntimeError('unexpected Xorg memory-barrier architecture chain')
    text = text.replace(needle, '#elif defined __loongarch__\n\n/* Order device accesses as well as normal memory on LoongArch. */\n#define mem_barrier() __asm__ __volatile__ ("dbar 0" : : : "memory")\n#define write_mem_barrier() mem_barrier()\n\n#elif defined __mips__\n')
    outputs[name] = text.encode()
    inputs[name] = hashlib.sha256(original).hexdigest()
    backend = 'xserver/hw/xfree86/os-support/bsd/arm64_video.c'
    original = (SOURCE/backend).read_bytes()
    # Preserve the original copyright and provenance comment. This backend
    # initializes PCI/console access without architecture-specific operations.
    outputs[backend.replace('arm64_video', 'generic64_video')] = original
    inputs[backend] = hashlib.sha256(original).hexdigest()
    return outputs, inputs



def apply_script(outputs, inputs):
    lines = ['#!/bin/sh', 'set -eu', 'source=${1:-/usr/xenocara}',
             'overlay=$(CDPATH= cd "$(dirname "$0")" && pwd)']
    # Validate the entire source and payload before replacing any file. Allow
    # known staged contents so interrupted applications can be repeated.
    for name, digest in inputs.items():
        allowed = [digest]
        if name in outputs:
            allowed.append(hashlib.sha256(outputs[name]).hexdigest())
        lines += [f'actual=$(sha256 -q "$source/{name}")',
                  f'case "$actual" in {"|".join(allowed)}) ;;',
                  f'*) echo "unrecognized source: {name}" >&2; exit 1;; esac']
    for name, data in outputs.items():
        digest = hashlib.sha256(data).hexdigest()
        lines += [f'test "$(sha256 -q "$overlay/{name}")" = {digest}']
        if name not in inputs:
            lines += [f'if test -e "$source/{name}"; then',
                      f'  test "$(sha256 -q "$source/{name}")" = {digest}', 'fi']
    for name in outputs:
        original = SOURCE/name
        if not original.exists():
            original = SOURCE/name.replace('generic64_video', 'arm64_video')
        mode = original.stat().st_mode & 0o777
        lines += [f'mkdir -p "$source/{Path(name).parent}"',
                  f'install -m {mode:o} "$overlay/{name}" "$source/{name}"']
    lines += ["printf 'XENOCARA_OVERLAY_OK: verified source and payload, installed adaptations\\n'"]
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'build/xenocara-overlay')
    args = parser.parse_args()
    output = args.output.resolve()
    # Never use source/download directories as an overlay destination.
    for protected in (ROOT/'upstream', ROOT/'downloads'):
        if output == protected or protected in output.parents:
            parser.error('overlay destination must not modify upstream or downloads')
    outputs, inputs = adaptations()
    for name, data in outputs.items():
        target = output/name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        original = SOURCE/name
        if not original.exists():
            original = SOURCE/name.replace('generic64_video', 'arm64_video')
        target.chmod(original.stat().st_mode & 0o777)
    (output/'apply.sh').write_text(apply_script(outputs, inputs))
    (output/'apply.sh').chmod(0o755)
    manifest = {'release': '8.0', 'upstream_sha256': inputs,
                'overlay_sha256': {name: hashlib.sha256(data).hexdigest()
                                   for name, data in outputs.items()}}
    (output/'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'Staged {len(outputs)} Xenocara adaptations in {output}')


if __name__ == '__main__':
    main()
