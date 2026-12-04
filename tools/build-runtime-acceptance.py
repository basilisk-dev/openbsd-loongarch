#!/usr/bin/env python3
"""Bundle native compiler-runtime and sndiod checks for an installed SMP guest."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--repetitions', type=int, default=10,
                    help='sndiod restart/playback cycles (1 to 100)')
args = parser.parse_args()
if args.output.exists():
    parser.error('output must not already exist')
if not 1 <= args.repetitions <= 100:
    parser.error('--repetitions must be between 1 and 100')
args.output.mkdir(parents=True)
for name in ('compiler-runtime-check.sh', 'mesa-tls-check.sh',
             'cxx-dlopen-check.sh', 'cache-sync-check.c'):
    shutil.copyfile(root/'bootstrap/user'/name, args.output/name)
subprocess.run(['python3', str(root/'tools/build-audio-check.py'), '--sndiod',
                '--restart-sndiod', '--repetitions', str(args.repetitions),
                '--output', str(args.output/'audio-check.sh')], check=True)
script = '''#!/bin/sh
set -eu
version=$(sysctl -n kern.osversion)
test "${version%#*}" = GENERIC.MP
test "$(sysctl -n hw.ncpuonline)" -eq 4
work=$(mktemp -d /tmp/integrated-runtime.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
'''
for path in sorted(args.output.iterdir()):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    script += f'ftp -V -o {path.name} "$CHECK_HTTP_ROOT/{path.name}"\n'
    script += f'test "$(sha256 -q {path.name})" = {digest}\n'
script += '''/bin/sh ./compiler-runtime-check.sh /usr/bin/clang /usr/bin/ld.lld
/bin/sh ./audio-check.sh
printf 'INTEGRATED_RUNTIME_AUDIO_OK\\n'
'''
(args.output/'check.sh').write_text(script)
for path in args.output.glob('*.sh'):
    subprocess.run(['sh', '-n', str(path)], check=True)
print('RUNTIME_BUNDLE_READY:', args.output,
      'runtime pending; captured WAV also requires check-audio-wav.py')
