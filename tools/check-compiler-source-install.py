#!/usr/bin/env python3
"""Check incremental compiler payload installation without a guest or live disk."""
import os
from pathlib import Path
import subprocess
import tempfile

script = Path(__file__).resolve().parent.parent/'bootstrap/user/compiler-source-install.sh'
with tempfile.TemporaryDirectory(prefix='compiler-source-install-') as temporary:
    base = Path(temporary)
    source, target = base/'payload', base/'root'
    source.mkdir()
    target.mkdir()
    for name in ('same', 'changed', 'new', 'mode', 'nested/with space'):
        path = source/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name)
        os.utime(path, (1000000000, 1000000000))
    for name in ('same', 'changed', 'mode'):
        (target/name).write_text(name if name != 'changed' else 'old')
        os.utime(target/name, (1100000000, 1100000000))
    (source/'mode').chmod(0o755)
    subprocess.run(['sh', str(script), str(source), str(target)], check=True)
    for path in source.rglob('*'):
        if path.is_file():
            installed = target/path.relative_to(source)
            assert installed.read_bytes() == path.read_bytes()
            if path.name == 'same':
                assert installed.stat().st_mtime == 1100000000
            else:
                assert installed.stat().st_mtime > 1100000000
    assert os.access(target/'mode', os.X_OK)
    stamps = {p: p.stat().st_mtime_ns for p in target.rglob('*') if p.is_file()}
    subprocess.run(['sh', str(script), str(source), str(target)], check=True)
    assert all(p.stat().st_mtime_ns == stamp for p, stamp in stamps.items())
    (source/'same').write_text('must not install')
    (source/'unsupported').symlink_to('same')
    result = subprocess.run(['sh', str(script), str(source), str(target)])
    assert result.returncode != 0
    assert (target/'same').read_text() == 'same'
print('COMPILER_SOURCE_INSTALL_OK: unchanged timestamps, changed/new files, executable mode, repeat and rejection')
