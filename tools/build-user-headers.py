#!/usr/bin/env python3
"""Stage release C/POSIX headers for cross builds (not a complete SDK yet)."""
from pathlib import Path
root = Path(__file__).resolve().parent.parent
src = root / 'upstream/openbsd-8.0'
out = root / 'build/user-sysroot/usr/include'
out.mkdir(parents=True, exist_ok=True)
def link(name, target):
    path = out / name
    if path.is_symlink():
        if path.readlink() == target:
            return
        path.unlink()
    path.symlink_to(target)
for header in (src / 'include').glob('*.h'):
    link(header.name, header)
for name in ('arpa', 'protocols', 'rpc'):
    link(name, src / 'include' / name)
for name in ('sys', 'net', 'netinet', 'netinet6', 'ufs', 'uvm', 'dev', 'crypto', 'nfs', 'net80211', 'netmpls', 'miscfs', 'ddb', 'msdosfs', 'isofs', 'ntfs'):
    link(name, src / 'sys' / name)
link('machine', root / 'port/sys/arch/loongarch64/include')
for name in ('endian.h', 'fcntl.h', 'syslog.h', 'termios.h', 'stdarg.h', 'stdint.h', 'varargs.h'):
    link(name, Path('sys') / name)
link('frame.h', Path('machine/frame.h'))
link('ncurses.h', src / 'lib/libcurses/curses.h')
for name in ('ber.h', 'util.h', 'imsg.h', 'ohash.h'):
    link(name, src / 'lib/libutil' / name)
for name in ('ncurses_dll.h', 'unctrl.h', 'term.h', 'termcap.h'):
    link(name, src / 'lib/libcurses' / name)
for name in ('zconf.h', 'zlib.h'):
    link(name, src / 'lib/libz' / name)
print(out)

# rpcsvc also contains generated headers; never write through a source symlink.
rpcsvc = out / 'rpcsvc'
if rpcsvc.is_symlink():
    rpcsvc.unlink()
rpcsvc.mkdir(exist_ok=True)
for header in (src / 'include/rpcsvc').glob('*.h'):
    link('rpcsvc/' + header.name, header)
