#!/usr/bin/env python3
"""Validate vnode-disk operations and independently read the saved nested FFS."""
from pathlib import Path
import subprocess
import sys
import tempfile
root = Path(__file__).resolve().parent.parent
result = root/'build/vnd-result.img'
subprocess.run([sys.executable, str(root/'tools/check-user.py'),
    sys.argv[1] if len(sys.argv) > 1 else 'qemu-system-loongarch64',
    str(root/'build/vnd-test.img'), '--save-image', str(result), *sys.argv[2:]], check=True)
with tempfile.TemporaryDirectory(prefix='vnd-check-', dir=root/'build') as tmp:
    nested = Path(tmp)/'nested.img'
    with nested.open('wb') as stream:
        subprocess.run([str(root/'build/host/ffs-cat'), str(result), '/nested.img'],
            stdout=stream, check=True)
    expected = (root/'build/vnd-test-root/expected').read_bytes()
    for name in ('created', 'renamed'):
        actual = subprocess.check_output([str(root/'build/host/ffs-cat'), str(nested), '/'+name])
        assert actual == expected, name
    for name in ('original', 'readonly'):
        missing = subprocess.run([str(root/'build/host/ffs-cat'), str(nested), '/'+name],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        assert missing.returncode != 0, name
print('PASS: independent host reads verify files written through the guest vnode disk')
