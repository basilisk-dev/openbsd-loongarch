#!/usr/bin/env python3
"""Assemble a workspace-local static C/C++ bootstrap SDK using the host LLVM tools."""
import json
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
subprocess.run(['python3', str(root/'tools/build-user-headers.py')], check=True)
sdk = root/'build/cross-sdk'
(sdk/'bin').mkdir(parents=True, exist_ok=True)
lib = sdk/'sysroot/usr/lib'
lib.mkdir(parents=True, exist_ok=True)
headers = sdk/'sysroot/usr/include'
if headers.is_symlink():
    headers.unlink()
headers.symlink_to(root/'build/user-sysroot/usr/include')
for name in ('crt0','crtbegin','crtend'):
    shutil.copy2(root/'build/csu'/f'{name}.o', lib/f'{name}.o')
for directory, name in [('libc','c'), ('libm','m'), ('libutil','util'),
                         ('libz','z'), ('compiler-rt','compiler_rt'),
                         ('libcxx','c++'), ('libcxxabi','c++abi'), ('pthread-static','pthread')]:
    shutil.copy2(root/'build'/directory/f'lib{name}.a', lib/f'lib{name}.a')
# Stage the release C++ headers plus OpenBSD's generated configuration overlay.
cxx = root/'build/user-sysroot/usr/include/c++/v1'
cxx.mkdir(parents=True, exist_ok=True)
for directory in [root/'upstream/openbsd-8.0/gnu/llvm/libcxx/include',
                  root/'upstream/openbsd-8.0/gnu/llvm/libcxxabi/include',
                  root/'upstream/openbsd-8.0/gnu/llvm/libunwind/include',
                  root/'upstream/openbsd-8.0/gnu/lib/libcxx/include/c++/v1']:
    for entry in directory.iterdir():
        if entry.name == 'CVS':
            continue
        target = cxx/entry.name
        if target.is_symlink():
            target.unlink()
        target.symlink_to(entry)
shutil.copy2(root/'bootstrap/user/static.ld', sdk/'static.ld')
config = {name: shutil.which(os.environ.get(env, default)) for name, env, default in
    [('clang', 'CLANG', 'clang'), ('linker', 'LD_LLD', 'ld.lld')]}
assert all(config.values()), config
(sdk/'host-tools.json').write_text(json.dumps(config, indent=2)+'\n')
linker = sdk/'bin/ld'
linker.write_text('''#!/usr/bin/env python3
# Translate the OpenBSD driver spelling for the Linux host LLD.
import json
import os
from pathlib import Path
import sys
sdk = Path(__file__).resolve().parent.parent
ld = json.loads((sdk/'host-tools.json').read_text())['linker']
os.execv(ld, [ld] + ['-no-pie' if arg == '-nopie' else arg for arg in sys.argv[1:]])
''')
linker.chmod(0o755)
launcher = sdk/'bin/loongarch64-openbsd-clang'
launcher.write_text('''#!/usr/bin/env python3
# Static C/C++ bootstrap configuration; not the native OpenBSD compiler driver.
import json
import os
from pathlib import Path
import sys
sdk = Path(__file__).resolve().parent.parent
config = json.loads((sdk/'host-tools.json').read_text())
args = [config['clang'], '--target=loongarch64-unknown-openbsd8.0',
    '--sysroot='+str(sdk/'sysroot'), '-march=loongarch64', '-mabi=lp64d',
    '-mno-lsx', '-mno-lasx', '-mno-relax', '-fno-emulated-tls', '-fno-pie']
if Path(sys.argv[0]).name.endswith('++'):
    args += ['--driver-mode=g++']
if not any(arg in sys.argv[1:] for arg in ('-c', '-S', '-E', '-fsyntax-only')):
    args += ['-static', '-nopie', '--ld-path='+str(sdk/'bin/ld'),
        '-Wl,-T,'+str(sdk/'static.ld')]
os.execv(config['clang'], args + sys.argv[1:])
''')
launcher.chmod(0o755)
shutil.copy2(launcher, sdk/'bin/loongarch64-openbsd-clang++')
print(launcher)
print(sdk/'bin/loongarch64-openbsd-clang++')
