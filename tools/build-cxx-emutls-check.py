#!/usr/bin/env python3
"""Package a native, staged C++ runtime rebuild with the candidate compiler."""
import argparse
import hashlib
import re
from pathlib import Path
import subprocess
import tarfile

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--resume', help='retained guest /usr/obj/cxx-emutls.* directory')
parser.add_argument('--install', action='store_true',
                    help='qualify and install the retained compiler/runtime instead of building')
args = parser.parse_args()
if args.install and not args.resume:
    parser.error('--install requires --resume')
if args.resume and not re.fullmatch(r'/usr/obj/cxx-emutls\.[A-Za-z0-9]+', args.resume):
    parser.error('--resume must name a private cxx-emutls work directory')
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
check = args.output/'runtime-check.sh'
check.write_bytes((root/'bootstrap/user/cxx-dlopen-check.sh').read_bytes())
prefix += 'export CXX_CHECK_SHA256=' + hashlib.sha256(check.read_bytes()).hexdigest() + '\n'
if args.resume:
    prefix += f'export CXX_REBUILD_WORK={args.resume}\n'
for name, variable in [('clang', 'CXX_COMPILER_SHA256'),
                       ('runtime.tgz', 'CXX_SOURCE_SHA256')]:
    digest = hashlib.sha256((args.output/name).read_bytes()).hexdigest()
    prefix += f'export {variable}={digest}\n'
script = 'cxx-emutls-install.sh' if args.install else 'cxx-emutls-build.sh'
(args.output/'check.sh').write_text(prefix + (root/'bootstrap/user'/script).read_text())
print(f'Use --check-files {args.output} --check-script {args.output}/check.sh')
