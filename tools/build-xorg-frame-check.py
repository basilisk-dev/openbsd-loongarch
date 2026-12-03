#!/usr/bin/env python3
"""Package the Xorg wsfb readback/scanout check for an installed guest."""
import argparse
import hashlib
from pathlib import Path

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True, help='new payload directory')
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=False)
source = (root/'bootstrap/user/x11-draw-check.c').read_bytes()
(args.output/'x11-draw-check.c').write_bytes(source)
(args.output/'check.sh').write_text(
    'export X11_SOURCE_SHA256='+hashlib.sha256(source).hexdigest()+'\n'+
    (root/'bootstrap/user/xorg-frame-check.sh').read_text())
print(f'Use --check-files {args.output} --check-script {args.output}/check.sh '
      '--usb-input --gpu-frame <new-kernel-frame.png> --x11-frame <new-Xorg-frame.png>')
