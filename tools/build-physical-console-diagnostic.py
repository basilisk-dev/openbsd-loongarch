#!/usr/bin/env python3
"""Replace only .profile in a copied RAMDISK for a boot-only console diagnosis.

Require a unique contiguous copy of the extracted file and keep its length
unchanged. No FFS metadata or pristine upstream file is modified. Refuse other
layouts rather than attempting to allocate filesystem blocks on the host.
"""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--kernel', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
if args.output.exists():
    parser.error('output must not exist')
rd = root/'build/host/rdsetroot'
cat = root/'build/host/ffs-cat'
profile = (root/'bootstrap/user/physical-console.profile').read_bytes()
with tempfile.TemporaryDirectory(dir=root/'build', prefix='console-diag-') as tmp:
    fs = Path(tmp)/'root.fs'
    subprocess.run([rd,'-x',args.kernel,fs],check=True)
    original = subprocess.check_output([cat,fs,'/.profile'])
    data = fs.read_bytes()
    if not original or data.count(original) != 1 or len(profile) > len(original):
        raise SystemExit('Unsupported .profile layout or insufficient allocated length')
    replacement = profile + b'\n' * (len(original) - len(profile))
    fs.write_bytes(data.replace(original,replacement,1))
    assert subprocess.check_output([cat,fs,'/.profile']) == replacement
    shutil.copyfile(args.kernel,args.output)
    subprocess.run([rd,args.output,fs],check=True)
    check = Path(tmp)/'readback.fs'
    subprocess.run([rd,'-x',args.output,check],check=True)
    assert check.read_bytes() == fs.read_bytes()
print('PHYSICAL_CONSOLE_IMAGE_OK: only same-size .profile contents changed, exact readback')
