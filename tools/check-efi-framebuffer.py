#!/usr/bin/env python3
"""Exercise the loader/kernel shared GOP validation and handoff layout."""
import ctypes as C
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
class Framebuffer(C.Structure):
    _fields_ = [('address', C.c_uint64), ('size', C.c_uint64)] + [
        (name, C.c_uint32) for name in ('width', 'height', 'stride', 'red', 'green', 'blue')]
with tempfile.TemporaryDirectory(prefix='efi-framebuffer-') as directory:
    source = Path(directory)/'test.c'
    library = Path(directory)/'test.so'
    source.write_text('#include <stdint.h>\n#include <stddef.h>\n' +
        (root/'port/sys/arch/loongarch64/include/bootinfo.h').read_text() + '''
int valid(const struct loongarch_bootfb *fb) { return loongarch_bootfb_valid(fb); }
size_t layout(unsigned n) {
    switch (n) {
    case 0: return offsetof(struct loongarch_bootinfo, symbols);
    case 1: return offsetof(struct loongarch_bootinfo, framebuffer);
    case 2: return sizeof(struct loongarch_bootinfo);
    default: return sizeof(struct loongarch_bootfb);
    }
}
''')
    subprocess.run([os.environ.get('CC','cc'), '-std=c99', '-Wall', '-Wextra',
        '-Werror', '-shared', '-fPIC', str(source), '-o', str(library)], check=True)
    lib = C.CDLL(str(library))
    lib.valid.argtypes = [C.POINTER(Framebuffer)]
    lib.layout.restype = C.c_size_t
    assert [lib.layout(i) for i in range(4)] == [344,360,400,C.sizeof(Framebuffer)]
    good = dict(address=0x8000000000, size=4096*768, width=1024, height=768,
        stride=4096, red=0xff0000, green=0xff00, blue=0xff)
    def check(expected, **changes):
        fb = Framebuffer(**(good | changes))
        assert bool(lib.valid(C.byref(fb))) == expected, changes
    check(True)
    check(True, red=0xff, blue=0xff0000)
    check(True, stride=4352, size=4352*768)
    for changes in (dict(address=0), dict(address=1<<48),
        dict(address=(1<<48)-4096), dict(size=0), dict(size=1<<30),
        dict(width=0), dict(height=0), dict(width=16385), dict(height=16385),
        dict(stride=4095), dict(stride=4000), dict(size=4096*768-1),
        dict(red=0), dict(red=0xf00000), dict(red=0xff00), dict(blue=0x55)):
        check(False, **changes)
print('EFI_FRAMEBUFFER_OK: shared validation and v3/v4/v5 handoff layout')
