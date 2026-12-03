#!/usr/bin/env python3
"""Check DRM's width-overflow macro at integer boundaries with strict warnings."""
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
header = root / 'port/sys/dev/pci/drm/include/linux/overflow.h'
source = r'''
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#define BITS_PER_TYPE(T) (8 * sizeof(T))
#include "overflow.h"
#define CHECK(T, S) do { \
    S input = 0; \
    assert(!overflows_type(input, T)); \
    input = (S)~(S)0; \
    assert((!!overflows_type(input, T)) == (sizeof(S) > sizeof(T))); \
} while (0)
#define ROW(T) do { \
    CHECK(T, uint8_t); CHECK(T, uint16_t); \
    CHECK(T, uint32_t); CHECK(T, uint64_t); \
} while (0)
int main(void) {
    ROW(uint8_t); ROW(uint16_t); ROW(uint32_t); ROW(uint64_t);
    uint64_t x = UINT32_MAX;
    assert(!overflows_type(x, uint32_t));
    assert(overflows_type(x + 1, uint32_t));
    x = UINT16_MAX;
    assert(!overflows_type(x, uint16_t));
    assert(overflows_type(x + 1, uint16_t));
    x = UINT8_MAX;
    assert(!overflows_type(x, uint8_t));
    assert(overflows_type(x + 1, uint8_t));
    uint32_t destination = 7;
    assert(overflows_type(UINT64_MAX, destination));
    assert(destination == 7);
    x = 0;
    assert(!overflows_type(x++, uint64_t));
    assert(x == 0); /* equal widths preserve short-circuit evaluation */
    x = UINT32_MAX;
    assert(!overflows_type(x++, uint32_t));
    assert(x == (uint64_t)UINT32_MAX + 1); /* evaluated exactly once */
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='loong-drm-overflow-') as temp:
    path = Path(temp)
    (path/'linux').mkdir()
    (path/'linux/limits.h').write_text('#include <limits.h>\n#include <stdint.h>\n')
    (path/'overflow.h').symlink_to(header)
    (path/'test.c').write_text(source)
    compilers = [compiler for compiler in ('cc', 'clang') if shutil.which(compiler)]
    for compiler in compilers:
        for opt in ('-O0', '-O2'):
            subprocess.run([compiler, '-std=gnu11', opt, '-Wall', '-Wextra',
                '-Werror', '-Wshift-count-overflow', '-I', str(path),
                str(path/'test.c'), '-o', str(path/'test')], check=True)
            subprocess.run([str(path/'test')], check=True)
            print(f'{compiler} {opt}: DRM width boundaries and evaluation passed')
