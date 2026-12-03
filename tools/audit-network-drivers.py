#!/usr/bin/env python3
"""Inventory upstream network attachments against the LoongArch candidates.

Configuration presence is not compilation or hardware-test evidence. This audit
includes architecture-specific declarations so unsupported buses stay visible.
"""
import argparse
import csv
from pathlib import Path
import re

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
source = root/'upstream/openbsd-8.0/sys'
paths = [source/'conf/files', *sorted(source.glob('dev/**/files.*')),
         *sorted(source.glob('arch/**/files.*'))]
network = set()
attachments = {}
for path in paths:
    for lineno, raw in enumerate(path.read_text().splitlines(), 1):
        line = raw.split('#', 1)[0].strip()
        declaration = re.match(r'device\s+(\w+)[^:]*:\s*(.*)', line)
        if declaration and re.search(r'\b(ether|ifnet|wlan)\b', declaration[2]):
            network.add(declaration[1])
        attachment = re.match(r'attach\s+(\w+)\s+at\s+(.*)', line)
        if attachment:
            parents = re.split(r'\s+with\s+|:', attachment[2])[0]
            for parent in parents.split(','):
                parent = parent.strip()
                if not re.fullmatch(r'\w+', parent):
                    raise SystemExit(f'Unrecognized attachment at {path}:{lineno}: {raw}')
                attachments.setdefault((attachment[1], parent), []).append(
                    f'{path.relative_to(source)}:{lineno}')

configured = {}
for name in ('GENERIC', 'GENERIC.MP', 'DRIVERS', 'DRIVERS.GPU'):
    path = root/'port/sys/arch/loongarch64/conf'/name
    for line in path.read_text().splitlines():
        match = re.match(r'(\w+)\*\s+at\s+(\w+)\?', line)
        if match:
            configured.setdefault(match.groups(), []).append(name)

# Reviewed exclusions are data, not deductions from a compiler failure.
exclusion_path = root/'docs/network-driver-exclusions.csv'
exclusions = {}
if exclusion_path.exists():
    with exclusion_path.open() as stream:
        for row in csv.DictReader(stream):
            key = (row['driver'], row['parent'])
            if key in exclusions or not row['reason'].strip():
                raise SystemExit(f'Invalid or duplicate exclusion: {key}')
            if key in configured:
                raise SystemExit(f'Configured attachment is also excluded: {key}')
            if key not in attachments or key[0] not in network:
                raise SystemExit(f'Exclusion no longer matches upstream: {key}')
            locations = '; '.join(attachments[key])
            if row['upstream_declaration'] != locations:
                raise SystemExit(f'Review changed upstream declaration for {key}')
            exclusions[key] = row['scope'] + ': ' + row['reason']

rows = []
for (driver, parent), locations in sorted(attachments.items()):
    if driver not in network:
        continue
    rows.append((driver, parent, '; '.join(locations),
                 '; '.join(configured.get((driver, parent), ())),
                 'configured; see driver-coverage.csv for evidence' if
                 (driver, parent) in configured else
                 ('excluded: ' + exclusions[(driver, parent)]) if
                 (driver, parent) in exclusions else 'pending dependency audit'))
args.output.parent.mkdir(parents=True, exist_ok=True)
with args.output.open('w', newline='') as stream:
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(('driver', 'parent', 'upstream_declaration',
                     'candidate_configuration', 'audit_status'))
    writer.writerows(rows)
missing = [(driver, parent) for driver, parent, _, configs, _ in rows
           if parent in ('pci', 'uhub') and not configs
           and (driver, parent) not in exclusions]
print(f'{len(rows)} network attachments inventoried; '
      f'{sum(bool(row[3]) for row in rows)} configured')
print('Reviewed exclusions:', len(exclusions))
print('Unexplained missing PCI/USB network attachments:', missing)
