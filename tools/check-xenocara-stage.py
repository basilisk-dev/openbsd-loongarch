#!/usr/bin/env python3
"""Check the staged Xorg selector and preservation of pristine release inputs."""
import hashlib
import json
import os
import re
import shutil
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
with tempfile.TemporaryDirectory(prefix='xenocara-stage-') as tmp:
    output = Path(tmp)/'overlay'
    subprocess.run(['python3', str(root/'tools/stage-xenocara.py'),
                    '--output', str(output)], check=True)
    manifest = json.loads((output/'manifest.json').read_text())
    for name, digest in manifest['upstream_sha256'].items():
        actual = hashlib.sha256((root/'upstream/xenocara-8.0'/name).read_bytes()).hexdigest()
        assert actual == digest, f'upstream modified: {name}'
    for name, digest in manifest['overlay_sha256'].items():
        assert hashlib.sha256((output/name).read_bytes()).hexdigest() == digest
    sets = Path(tmp)/'sets'
    shutil.copytree(root/'upstream/xenocara-8.0/distrib/sets', sets)
    for group in ('xbase', 'xetc', 'xfont', 'xserv', 'xshare'):
        name = f'lists/{group}/md.loongarch64'
        shutil.copyfile(output/'distrib/sets'/name, sets/name)
        result = subprocess.check_output(['sh', 'gensetlist', group], cwd=sets,
                                        env=dict(os.environ, MACHINE='loongarch64'), text=True)
        paths = result.splitlines()
        assert paths and all(path.startswith('./') and '..' not in path.split('/')
                             for path in paths)
        assert len(paths) == len(set(paths)), f'duplicate entries in {group}'
        if group == 'xserv':
            for path in ('bin/Xorg', 'lib/modules/drivers/wsfb_drv.so',
                         'lib/modules/dri/swrast_dri.so', 'lib/modules/extensions/libglx.so'):
                assert './usr/X11R6/'+path in paths
        print(f'{group}: upstream gensetlist produced {len(paths)} unique paths')
    configure = output/'xserver/configure'
    subprocess.run(['sh', '-n', str(configure)], check=True)
    text = configure.read_text()
    start = text.index('case $host_cpu in\n  aarch64*|loongarch64*)')
    end = text.index('\n\n if test "x$ALPHA_VIDEO"', start)
    selector = text[start:end]
    for cpu, generic, riscv in [('loongarch64', 'yes', 'no'),
                                ('aarch64', 'yes', 'no'),
                                ('riscv64', 'no', 'yes')]:
        script = (f'host_cpu={cpu}\nhost_os=openbsd8.0\n' + selector +
                  '\nprintf "%s %s %s\\n" "${GENERIC64_VIDEO:-no}" '
                  '"${RISCV64_VIDEO:-no}" "$GLX_ARCH_DEFINES"\n')
        result = subprocess.run(['sh'], input=script, text=True,
                                cwd=tmp, capture_output=True, check=True)
        assert result.stdout.strip() == f'{generic} {riscv} -D__GLX_ALIGN64', result
        print(f'{cpu}: backend and GLX alignment selection verified')
    backend = 'xserver/hw/xfree86/os-support/bsd/'
    for name in ('Makefile.am', 'Makefile.in'):
        rules = (output/backend/name).read_text()
        assert 'generic64_video.c' in rules and 'GENERIC64_VIDEO' in rules
        assert 'arm64_video' not in rules and 'ARM64_VIDEO' not in rules
    assert (output/backend/'generic64_video.c').read_bytes() == (
        root/'upstream/xenocara-8.0'/backend/'arm64_video.c').read_bytes()
    fixture = Path(tmp)/'barriers.c'
    fixture.write_text('#include <X11/Xmd.h>\n#include "compiler.h"\n'
                       'void full_fence(void) { mem_barrier(); }\n'
                       'void write_fence(void) { write_mem_barrier(); }\n')
    obj = Path(tmp)/'barriers.o'
    source = root/'upstream/xenocara-8.0'
    command = [str(root/'build/cross-sdk/bin/loongarch64-openbsd-clang'),
               '-O2', '-Wall', '-Wextra', '-Werror', '-c', str(fixture), '-o', str(obj)]
    for include in (output/'xserver/hw/xfree86/common',
                    source/'proto/xorgproto/include', source/'lib/pixman/pixman',
                    source/'lib/pixman/mk'):
        command += ['-I', str(include)]
    subprocess.run(command, check=True)
    disassembly = subprocess.check_output(['llvm-objdump', '-d', str(obj)], text=True)
    assert 'elf64-loongarch' in disassembly
    for symbol in ('full_fence', 'write_fence'):
        body = disassembly.split(f'<{symbol}>:', 1)[1].split('\n\n', 1)[0]
        assert len(re.findall(r'\bdbar\s+0\b', body)) == 1, body
    print('LoongArch Xorg full/write memory barriers each emit dbar 0')
print('XENOCARA_STAGE_OK: sources, platform selection and barrier codegen; server build still required')
