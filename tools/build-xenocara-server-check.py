#!/usr/bin/env python3
"""Package the Xenocara server overlay and native Xvfb drawing check."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tarfile
import tempfile

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True, help='new payload directory')
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=False)
with tempfile.TemporaryDirectory(prefix='xenocara-server-check-') as temporary:
    overlay = Path(temporary)/'overlay'
    subprocess.run(['python3', str(root/'tools/stage-xenocara.py'),
                    '--output', str(overlay)], check=True)
    archive = args.output/'payload.tgz'
    with tarfile.open(archive, 'w:gz') as stream:
        stream.add(overlay, arcname='overlay')
        stream.add(root/'bootstrap/user/x11-draw-check.c', arcname='x11-draw-check.c')
        stream.add(root/'bootstrap/user/glx-draw-check.c', arcname='glx-draw-check.c')
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (args.output/'check.sh').write_text('export XSERVER_PAYLOAD_SHA256=' + digest + '\n' +
        (root/'bootstrap/user/xenocara-server-check.sh').read_text())
print(f'Use --check-files {args.output} --check-script {args.output}/check.sh')
