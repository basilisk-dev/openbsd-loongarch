#!/usr/bin/env python3
"""Bundle the kernel profiling workload for check-debugger.py --check-script."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, default=root/'build/kernel-profile-check.sh')
parser.add_argument('--kernel', type=Path, help='exact profiling kernel for gprof report validation')
parser.add_argument('--disk-output', type=Path, help='new read-only check disk for the matching kernel')
args = parser.parse_args()
if bool(args.kernel) != bool(args.disk_output):
    parser.error('--kernel and --disk-output must be used together')
if args.disk_output and args.disk_output.exists():
    parser.error('check disk output already exists')
if args.kernel and args.output.resolve() in (args.kernel.resolve(), args.disk_output.resolve()):
    parser.error('script output must differ from the kernel and check disk')
report_check = ''
if args.kernel:
    with tempfile.TemporaryDirectory(prefix='kernel-profile-report-') as directory:
        stage = Path(directory)
        shutil.copyfile(args.kernel, stage/'bsd.profile')
        digest = hashlib.sha256((stage/'bsd.profile').read_bytes()).hexdigest()
        size = max(32, ((stage/'bsd.profile').stat().st_size + (1 << 20) - 1) // (1 << 20) + 16)
        subprocess.run(['python3', str(root/'tools/build-root-image.py'),
                        '--source', str(stage), '--output', str(args.disk_output),
                        '--size-mib', str(size)], check=True)
    report_check = f'''
mkdir -p /mnt/profile-kernel
(cd /dev; sh MAKEDEV sd1)
mount -r /dev/sd1a /mnt/profile-kernel
test "$(sha256 -q /mnt/profile-kernel/bsd.profile)" = {digest}
gprof /mnt/profile-kernel/bsd.profile "$work"/gmon-*.out > "$work/report.txt"
grep -q 'sys_getppid' "$work/report.txt"
grep -q 'sys_read' "$work/report.txt"
umount /mnt/profile-kernel
echo KERNEL_PROFILE_REPORT_OK
'''
source = (root/'bootstrap/user/kernel-profile-check.c').read_text()
script = '''set -eu
cd /home
work=$(mktemp -d kernel-profile.XXXXXXXX)
trap 'kgmon -h; rm -rf "$work"' EXIT
cat > "$work/check.c" <<'PROFILE_C_END'
''' + source + '''PROFILE_C_END
cc -O2 -Wall -Wextra -Werror "$work/check.c" -o "$work/check"
kgmon -h -r
"$work/check" empty
"$work/check" run
(cd "$work"; kgmon -h -p
for file in gmon-*.out; do test -s "$file"; done)
@REPORT_CHECK@
kgmon -h -r
"$work/check" empty
echo KERNEL_PROFILE_OK
'''
script = script.replace('@REPORT_CHECK@', report_check)
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(script)
print(args.output)
