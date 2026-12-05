#!/usr/bin/env python3
"""Package an isolated candidate compiler and its ABI return-check workload."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--compiler', type=Path, required=True)
parser.add_argument('--disk-output', type=Path, required=True)
parser.add_argument('--script-output', type=Path, required=True)
parser.add_argument('--mismatch-only', action='store_true')
parser.add_argument('--driver-default', action='store_true',
                    help='test driver defaults instead of explicit cc1 selection')
args = parser.parse_args()
paths = [p.resolve() for p in (args.compiler, args.disk_output, args.script_output)]
if len(set(paths)) != 3 or args.disk_output.exists():
    parser.error('use distinct paths and a new check disk output')
with tempfile.TemporaryDirectory(prefix='compiler-return-input-') as directory:
    stage = Path(directory)
    shutil.copyfile(args.compiler, stage/'clang')
    (stage/'clang').chmod(0o755)
    shutil.copyfile(root/'bootstrap/user/compiler-return-check.c', stage/'check.c')
    shutil.copyfile(root/'bootstrap/user/compiler-return-check.cc', stage/'check.cc')
    for suffix in ('c', 'S'):
        shutil.copyfile(root/f'bootstrap/user/compiler-return-mismatch.{suffix}',
                        stage/f'mismatch.{suffix}')
    digest = hashlib.sha256((stage/'clang').read_bytes()).hexdigest()
    size = max(32, ((stage/'clang').stat().st_size + (1 << 20) - 1) // (1 << 20) + 16)
    subprocess.run(['python3', str(root/'tools/build-root-image.py'),
                    '--source', str(stage), '--output', str(args.disk_output),
                    '--size-mib', str(size)], check=True)
script = '''set -eu
ulimit -c 0
work=$(mktemp -d /home/compiler-return.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
mkdir -p /mnt/compiler-return
(cd /dev; sh MAKEDEV sd1)
mount -r /dev/sd1a /mnt/compiler-return
candidate=/mnt/compiler-return/clang
resource=$(cc -print-resource-dir)
test "$(sha256 -q "$candidate")" = @DIGEST@
"$candidate" --version
'''
if args.driver_default:
    script += '''"$candidate" -resource-dir "$resource" -### -c /mnt/compiler-return/check.c 2> "$work/driver"
    grep -q '"-ret-protector"' "$work/driver"
    grep -q '"-D_RET_PROTECTOR"' "$work/driver"
    for option in -fno-ret-protector -fno-stack-protector -pg --target=loongarch64-unknown-linux-gnu; do
        "$candidate" -resource-dir "$resource" $option -### -c /mnt/compiler-return/check.c 2> "$work/driver"
        if grep -q '"-ret-protector"' "$work/driver"; then exit 1; fi
        if grep -q '"-D_RET_PROTECTOR"' "$work/driver"; then exit 1; fi
    done
    echo COMPILER_RETURN_DRIVER_OK
'''
if not args.mismatch_only:
    script += '''for optimization in 0 2; do
  for frame in -fomit-frame-pointer -fno-omit-frame-pointer; do
    "$candidate" -resource-dir "$resource" -fno-stack-protector -Xclang -ret-protector -O$optimization $frame -S /mnt/compiler-return/check.c -o "$work/check.s"
    grep -q __retguard_ "$work/check.s"
    grep -q break "$work/check.s"
    "$candidate" --driver-mode=g++ -resource-dir "$resource" -std=c++17 -pthread -fno-stack-protector -Xclang -ret-protector -O$optimization $frame -S /mnt/compiler-return/check.cc -o "$work/check-cxx.s"
    grep -q __retguard_ "$work/check-cxx.s"
    grep -q break "$work/check-cxx.s"
    for mode in pie static-pie static; do
        case $mode in
        pie) flags= ;;
        static-pie) flags="-static -pie" ;;
        static) flags="-static -nopie" ;;
        esac
        "$candidate" -resource-dir "$resource" -fno-stack-protector -Xclang -ret-protector -O$optimization $frame $flags /mnt/compiler-return/check.c -o "$work/check"
        "$work/check"
        "$candidate" --driver-mode=g++ -resource-dir "$resource" -std=c++17 -pthread -fno-stack-protector -Xclang -ret-protector -O$optimization $frame $flags /mnt/compiler-return/check.cc -o "$work/check-cxx"
        "$work/check-cxx"
        echo "COMPILER_RETURN_MODE_OK: O$optimization $frame $mode"
    done
done
done
echo COMPILER_RETURN_ABI_OK
'''
script += '''for optimization in 0 2; do
    for mode in pie static-pie static; do
        case $mode in
        pie) flags= ;;
        static-pie) flags="-static -pie" ;;
        static) flags="-static -nopie" ;;
        esac
        "$candidate" -resource-dir "$resource" -fno-stack-protector -Xclang -ret-protector -fno-omit-frame-pointer -O$optimization $flags /mnt/compiler-return/mismatch.c /mnt/compiler-return/mismatch.S -o "$work/mismatch"
        "$work/mismatch"
        echo "COMPILER_RETURN_MISMATCH_MODE_OK: O$optimization $mode"
    done
done
umount /mnt/compiler-return
echo COMPILER_RETURN_CHECKS_OK
'''
if args.driver_default:
    script = script.replace('-fno-stack-protector -Xclang -ret-protector', '')
script = script.replace('@DIGEST@', digest)
args.script_output.parent.mkdir(parents=True, exist_ok=True)
args.script_output.write_text(script)
print(args.script_output)
