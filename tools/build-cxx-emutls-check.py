#!/usr/bin/env python3
"""Package a native, staged C++ runtime rebuild with the candidate compiler."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tarfile

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=False)
subprocess.run(['llvm-strip', '--strip-debug', '-o', str(args.output/'clang'),
                str(root/'build/native-llvm/bin/clang')], check=True)
archive = args.output/'runtime.tgz'
with tarfile.open(archive, 'w:gz') as stream:
    stream.add(root/'bootstrap/user/cxx-dlopen-check.sh', arcname='cxx-dlopen-check.sh')
    for name in ['gnu/lib/libcxx', 'gnu/lib/libcxxabi', 'gnu/llvm/libcxx',
                 'gnu/llvm/libcxxabi', 'gnu/llvm/libunwind', 'gnu/llvm/libc']:
        stream.add(root/'upstream/openbsd-8.0'/name, arcname=name)
prefix = ''
for name, variable in [('clang', 'CXX_COMPILER_SHA256'),
                       ('runtime.tgz', 'CXX_SOURCE_SHA256')]:
    digest = hashlib.sha256((args.output/name).read_bytes()).hexdigest()
    prefix += f'export {variable}={digest}\n'
(args.output/'check.sh').write_text(prefix +
    (root/'bootstrap/user/cxx-emutls-build.sh').read_text())
print(f'Use --check-files {args.output} --check-script {args.output}/check.sh')
