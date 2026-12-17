#!/usr/bin/env python3
"""Package the Xorg wsfb readback/scanout check for an installed guest."""
import argparse
import hashlib
from pathlib import Path

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True, help='new payload directory')
parser.add_argument('--input', action='store_true', help='also verify QMP-injected X11 input events')
parser.add_argument('--auto-config', action='store_true',
                    help='exercise normal Xorg device discovery instead of an explicit wsfb/wskbd configuration')
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=False)
source = (root/'bootstrap/user/x11-draw-check.c').read_bytes()
(args.output/'x11-draw-check.c').write_bytes(source)
prefix = 'export X11_SOURCE_SHA256='+hashlib.sha256(source).hexdigest()+'\n'
if args.auto_config:
    prefix += 'export XORG_AUTOCONFIG=1\n'
glx = (root/'bootstrap/user/glx-draw-check.c').read_bytes()
(args.output/'glx-draw-check.c').write_bytes(glx)
prefix += 'export GLX_SOURCE_SHA256='+hashlib.sha256(glx).hexdigest()+'\n'
if args.input:
    inputs = (root/'bootstrap/user/x11-input-check.c').read_bytes()
    (args.output/'x11-input-check.c').write_bytes(inputs)
    prefix += 'export X11_INPUT_SHA256='+hashlib.sha256(inputs).hexdigest()+'\n'
(args.output/'check.sh').write_text(prefix+
    (root/'bootstrap/user/xorg-frame-check.sh').read_text())
print(f'Use --check-files {args.output} --check-script {args.output}/check.sh '
      '--usb-input --gpu-frame <new-kernel-frame.png> --x11-frame <new-Xorg-frame.png>')
if args.input:
    print('Also pass --x11-input to the installed guest runner.')
