#!/usr/bin/env python3
"""Check the staged Xorg selector and preservation of pristine release inputs."""
import hashlib
import json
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
print('XENOCARA_STAGE_OK: source preservation and platform selection; server build still required')
