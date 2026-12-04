#!/usr/bin/env python3
"""Regression: DDB must use the loader's separate ELF symbol buffer."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
source = (root/'port/sys/ddb/db_sym.c').read_text()
body = source[source.index('void\nddb_init(void)'):source.index('\nint\ndb_eqname(')]
preamble = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
/* Select only the architecture under test, even on an amd64 test host. */
#undef __sparc64__
#undef __mips__
#undef __amd64__
#undef __i386__
#define __loongarch__ 1
typedef uintptr_t vaddr_t;
static unsigned long symbol_buffer[128];
char *ssym, *esym;
char end[8];
static int calls;
static int db_elf_sym_init(int size, void *start, void *finish, const char *name)
{
    assert(start == symbol_buffer);
    assert(finish == (char *)symbol_buffer + sizeof(symbol_buffer));
    assert(size == sizeof(symbol_buffer));
    assert(strcmp(name, "bsd") == 0);
    calls++;
    return 1;
}
'''
tests = r'''
int main(void)
{
    ssym = (char *)symbol_buffer;
    esym = ssym + sizeof(symbol_buffer);
    ddb_init();
    assert(calls == 1);
    ssym = esym = NULL; /* Direct boot without loader symbols. */
    ddb_init();
    assert(calls == 1);
    ssym = esym = (char *)symbol_buffer; /* Empty buffer. */
    ddb_init();
    assert(calls == 1);
    puts("PASS: DDB uses separate loader symbols and tolerates absent symbols");
}
'''
with tempfile.TemporaryDirectory(prefix='ddb-symbol-start-') as directory:
    path = Path(directory)
    (path/'check.c').write_text(preamble + body + tests)
    subprocess.run(['cc', '-O2', '-Wall', '-Wextra', '-Werror',
                    str(path/'check.c'), '-o', str(path/'check')], check=True)
    subprocess.run([str(path/'check')], check=True)
