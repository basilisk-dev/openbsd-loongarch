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


def source_path(name):
    """Return the release input supplying an output's contents/mode."""
    return SOURCE/name.replace('generic64_video', 'arm64_video').replace(
        '/md.loongarch64', '/md.riscv64')


def set_lists():
    # The default LoongArch build selects software Mesa and wsfb. Keep all
    # common GL/DRI, libdrm, server and input files; omit only explicitly
    # unselected Radeon/Vulkan and video-DDX outputs. Expanding those build
    # selections requires expanding these lists and native inventory checks.
    excluded = {'xbase': {
        './usr/X11R6/lib/libvulkan_radeon.so',
        './usr/X11R6/share/vulkan/icd.d/radeon_icd.riscv64.json'}, 'xserv': set()}
    for name in ('r300_dri', 'r600_dri', 'r600_drv_video',
                 'radeonsi_dri', 'radeonsi_drv_video'):
        excluded['xserv'].add('./usr/X11R6/lib/modules/dri/'+name+'.so')
    for name, extensions in (('amdgpu', ('so',)), ('ati', ('la', 'so')),
                             ('radeon', ('la', 'so')), ('wsudl', ('la', 'so'))):
        excluded['xserv'].add('./usr/X11R6/man/man4/'+name+'.4')
        for ext in extensions:
            excluded['xserv'].add('./usr/X11R6/lib/modules/drivers/'+name+'_drv.'+ext)
    for name in ('amdgpu', 'radeon'):
        excluded['xserv'].add('./usr/X11R6/share/X11/xorg.conf.d/10-'+name+'.conf')
    outputs, inputs = {}, {}
    for name in ('driver/Makefile', 'lib/mesa/mk/config.mk'):
        original = (SOURCE/name).read_bytes()
        if b'loongarch' in original.lower():
            raise RuntimeError(f'{name}: review new architecture selection against set lists')
        inputs[name] = hashlib.sha256(original).hexdigest()
    for group in ('xbase', 'xetc', 'xfont', 'xserv', 'xshare'):
        name = 'distrib/sets/lists/'+group+'/md.riscv64'
        original = (SOURCE/name).read_bytes()
        lines = original.decode().splitlines()
        omitted = excluded.get(group, set())
        if not omitted.issubset(lines) or len(lines) != len(set(lines)):
            raise RuntimeError(f'{name}: unexpected release set inventory')
        result = [line for line in lines if line not in omitted]
        outputs[name.replace('md.riscv64', 'md.loongarch64')] = (
            ''.join(line+'\n' for line in result)).encode()
        inputs[name] = hashlib.sha256(original).hexdigest()
    return outputs, inputs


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
    lists, list_inputs = set_lists()
    outputs.update(lists)
    inputs.update(list_inputs)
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
        original = source_path(name)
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
        original = source_path(name)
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
