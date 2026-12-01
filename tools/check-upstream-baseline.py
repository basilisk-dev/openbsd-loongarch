#!/usr/bin/env python3
"""Detect changed upstream files hidden by existing port overlays."""
import argparse
import hashlib
import json
from pathlib import Path
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--upstream', type=Path, default=root/'upstream/openbsd-8.0',
    help='extracted upstream tree to compare, including a candidate new release')
args = parser.parse_args()
baseline = json.loads((root/'docs/upstream-baseline.json').read_text())
problems = []
for name, expected in baseline['files'].items():
    upstream = args.upstream/name
    if not (root/'port'/name).is_file():
        problems.append(f'{name}: stale baseline; overlay no longer exists')
    if not upstream.is_file():
        problems.append(f'{name}: upstream file missing; review removal or rename')
    elif hashlib.sha256(upstream.read_bytes()).hexdigest() != expected:
        problems.append(f'{name}: upstream changed; merge fixes before replacing baseline')
for overlay in sorted((root/'port').rglob('*')):
    if not overlay.is_file():
        continue
    name = overlay.relative_to(root/'port').as_posix()
    if (args.upstream/name).is_file() and name not in baseline['files']:
        problems.append(f'{name}: unrecorded upstream file overlaps port; review required')
if problems:
    raise SystemExit('\n'.join(problems))
print(f"UPSTREAM_BASELINE_OK: {len(baseline['files'])} overlaid upstream files match OpenBSD {baseline['release']}")
