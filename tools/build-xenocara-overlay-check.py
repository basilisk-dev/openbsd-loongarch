#!/usr/bin/env python3
"""Package a native Xenocara overlay integrity test for an installed guest."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True, help='new payload directory')
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=False)
with tempfile.TemporaryDirectory(prefix='xenocara-overlay-check-') as temporary:
    stage = Path(temporary)
    overlay = stage/'overlay'
    subprocess.run(['python3', str(root/'tools/stage-xenocara.py'),
                    '--output', str(overlay)], check=True)
    manifest = json.loads((overlay/'manifest.json').read_text())
    pristine = stage/'pristine'
    for name in manifest['upstream_sha256']:
        target = pristine/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root/'upstream/xenocara-8.0'/name, target)
    archive = args.output/'payload.tgz'
    with tarfile.open(archive, 'w:gz') as stream:
        stream.add(pristine, arcname='pristine')
        stream.add(overlay, arcname='overlay')
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (args.output/'check.sh').write_text('export OVERLAY_CHECK_SHA256=' + digest + '\n' +
        (root/'bootstrap/user/xenocara-overlay-check.sh').read_text())
print(f'Use --check-files {args.output} --check-script {args.output}/check.sh')
