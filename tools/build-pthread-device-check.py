#!/usr/bin/env python3
"""Generate unmodified pthread regressions requiring PTYs, BPF and /dev/zero."""
from pathlib import Path

root = Path(__file__).resolve().parent.parent
source = root / 'upstream/openbsd-8.0/regress/lib/libpthread'
script = '''(cd /dev && sh MAKEDEV all sd1)
for node in zero bpf ptyp0; do test -c /dev/$node; done
for node in sd0c sd1c; do test -b /dev/$node; done
work=$(mktemp -d /tmp/pthread-device.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
'''
files = {'test.h': source / 'include/test.h'}
for name in ('cancel', 'pcap', 'poll'):
    files[f'{name}.c'] = source / f'{name}/{name}.c'
for name, path in files.items():
    script += f"cat > {name} <<'SOURCE_END'\n{path.read_text()}\nSOURCE_END\n"
script += '''cc -O2 -pthread -I. cancel.c -lutil -o cancel
cc -O2 -pthread -I. pcap.c -lpcap -o pcap
cc -O2 -pthread -I. poll.c -lutil -o poll
for name in cancel pcap poll; do
    ./$name
    echo PTHREAD_DEVICE_OK:$name
done
'''
output = root / 'build/pthread-device-check.sh'
output.write_text(script)
print(output)
