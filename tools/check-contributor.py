#!/usr/bin/env python3
"""Run small source regressions without upstream downloads or a target machine."""
import ast
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parent.parent
if sys.version_info < (3, 11):
    raise SystemExit('Python 3.11 or newer is required')

sources = sorted((root / 'tools').rglob('*.py'))
for source in sources:
    ast.parse(source.read_text(), filename=str(source))
print(f'PYTHON_SYNTAX_OK: {len(sources)} tools', flush=True)

for name in ('check-intc-delivery.py', 'check-intc-probe.py',
             'check-ehci-handoff.py', 'check-kernel-config-timestamps.py',
             'check-efi-boot-selection.py', 'check-efi-boot-options.py'):
    subprocess.run([sys.executable, str(root / 'tools' / name)],
                   cwd=root, check=True)
print('CONTRIBUTOR_CHECKS_OK: source regressions only; no kernel or hardware qualification')
