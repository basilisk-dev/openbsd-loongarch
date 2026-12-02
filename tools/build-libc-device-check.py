#!/usr/bin/env python3
"""Generate original libc mmap/write tests that need complete device fixtures."""
from pathlib import Path

root = Path(__file__).resolve().parent.parent
source = root / 'upstream/openbsd-8.0/regress/lib/libc/sys'
script = '''(cd /dev && sh MAKEDEV all sd1)
test -c /dev/zero
test -b /dev/sd0c
work=$(mktemp -d /tmp/libc-device.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
'''
for name in ('t_mmap.c', 't_write.c', 'atf-c.c', 'atf-c.h', 'macros.h'):
    script += f"cat > {name} <<'SOURCE_END'\n{(source / name).read_text()}\nSOURCE_END\n"
script += '''for name in t_mmap t_write; do
    cc -O2 -std=gnu99 -I. $name.c atf-c.c -o $name
done
./t_mmap -r 1
./t_mmap -c 1
echo LIBC_DEVICE_OK:mmap_block
./t_write -r 7
./t_write -c 7
echo LIBC_DEVICE_OK:read_fault
'''
output = root / 'build/libc-device-check.sh'
output.write_text(script)
print(output)
