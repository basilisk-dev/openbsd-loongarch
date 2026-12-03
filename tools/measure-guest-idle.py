#!/usr/bin/env python3
"""Measure Linux host CPU time for a live QEMU guest during a marked idle window.

Start alongside check-installed-release.py with installed-idle-check.sh.
This reports measurements; it does not infer a portable pass threshold.
"""
import argparse
import json
import os
from pathlib import Path
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--pid', type=int, required=True)
parser.add_argument('--log', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--timeout', type=int, default=600)
args = parser.parse_args()
if args.output.exists():
    parser.error('output must be a new file')
proc = Path('/proc') / str(args.pid)
command = (proc / 'cmdline').read_bytes().split(b'\0')
if not command or b'qemu-system-loongarch64' not in Path(os.fsdecode(command[0])).name.encode():
    parser.error('PID must identify a live LoongArch QEMU process')

def stat(path):
    data = path.read_text()
    end = data.rindex(')')
    fields = data[end + 2:].split()
    return {'name': data[data.index('(') + 1:end],
            'ticks': int(fields[11]) + int(fields[12]),
            'start': int(fields[19])}

identity = stat(proc / 'stat')['start']
def lines():
    return args.log.read_bytes().replace(b'\r', b'').split(b'\n')[:-1] if args.log.exists() else []

deadline = time.monotonic() + args.timeout
while b'INSTALLED_IDLE_READY' not in lines():
    if stat(proc / 'stat')['start'] != identity:
        raise SystemExit('QEMU PID changed')
    if time.monotonic() >= deadline:
        raise SystemExit('idle-ready marker missing')
    time.sleep(0.2)
if b'INSTALLED_IDLE_DONE' in lines():
    raise SystemExit('idle window already ended')

def sample():
    if stat(proc / 'stat')['start'] != identity:
        raise SystemExit('QEMU PID changed')
    result = {}
    for task in (proc / 'task').iterdir():
        try:
            result[task.name] = stat(task / 'stat')
        except FileNotFoundError:
            pass
    return result

start = sample()
begin = time.monotonic()
time.sleep(10)
end = sample()
elapsed = time.monotonic() - begin
if b'INSTALLED_IDLE_DONE' in lines():
    raise SystemExit('measurement exceeded idle window')
rows = [{'tid': tid, 'name': entry['name'], 'cpu_percent': round(
    (entry['ticks'] - start[tid]['ticks']) / os.sysconf('SC_CLK_TCK') / elapsed * 100, 2)}
    for tid, entry in end.items()
    if tid in start and entry['start'] == start[tid]['start']]
result = {'pid': args.pid, 'command': [os.fsdecode(x) for x in command if x],
          'sample_seconds': elapsed, 'threads': rows,
          'total_cpu_percent': round(sum(row['cpu_percent'] for row in rows), 2),
          'new_threads': sorted(set(end) - set(start)),
          'exited_threads': sorted(set(start) - set(end))}
with args.output.open('x') as output:
    json.dump(result, output, indent=2)
    output.write('\n')
print(json.dumps(result, indent=2))
