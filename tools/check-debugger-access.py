#!/usr/bin/env python3
"""Run debugger memory access against synthetic RAM and stopped-CPU mocks.

The real walker, access routines and RAM containment query are used. This does
not test hardware CPU stopping or instruction-cache synchronization.
"""
import os
from pathlib import Path
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
machine = root / 'port/sys/arch/loongarch64'
dump = (machine / 'loongarch64/dump.c').read_text()
query = re.search(r'int\nloongarch_pa_is_ram\(.*?\n}\n', dump, re.S).group(0)
header = r"""
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <assert.h>
#include <stdio.h>
#include <sys/types.h>
#include <machine/vmparam.h>
#include <machine/pte.h>
#include <machine/db_memory.h>
typedef uint64_t vaddr_t, paddr_t, psize_t;
#define PAGE_SIZE 4096
#define PAGE_MASK 4095
#define MIN(a,b) ((a)<(b)?(a):(b))
extern unsigned char ram[65536];
#define PHYS_TO_DMAP(pa) ((uintptr_t)(ram+(pa)))
struct pmap { uint64_t pm_rootpa; };
typedef struct pmap *pmap_t;
extern struct pmap kernel;
#define pmap_kernel() (&kernel)
struct vmspace { struct { pmap_t pmap; } vm_map; };
struct proc { struct vmspace *p_vmspace; };
extern struct proc *curproc;
typedef struct { uint64_t start, size; } phys_ram_seg_t;
extern struct inventory { unsigned nram_segs; phys_ram_seg_t ram_segs[8]; } dump_header;
int loongarch_pa_is_ram(paddr_t, psize_t);
int db_cpus_stopped(void);
void db_sync_instruction(void);
void db_error(char *);
void db_read_bytes(vaddr_t, size_t, void *);
void db_write_bytes(vaddr_t, size_t, void *);
"""
harness = r"""
unsigned char ram[65536] __attribute__((aligned(8)));
struct pmap kernel = {0x1000};
struct proc *curproc;
struct inventory dump_header = {3, {{0x1000,0x4000},{0x8000,0x1000},{0xa000,0x1000}}};
static int stopped=1, errors, syncs;
int db_cpus_stopped(void) { return stopped; }
void db_sync_instruction(void) { syncs++; }
void db_error(char *s) { assert(s && *s); errors++; }
static void entry(uint64_t table, uint64_t va, int level, uint64_t value) {
    uint64_t *p=(void *)(ram+table);
    p[LA_PT_INDEX(va,level)]=value;
}
static void mapping(uint64_t va, uint64_t pa) {
    for (int level=3; level>0; level--)
        entry((4-level)*0x1000,va,level,(5-level)*0x1000);
    entry(0x4000,va,0,pa|LA_PTE_PRESENT);
}
int main(void) {
    uint64_t va=VM_MIN_KERNEL_ADDRESS+0x200000;
    unsigned char input[32], output[32], saved[65536];
    for(unsigned i=0;i<sizeof(input);i++) input[i]=i+1;
    assert(loongarch_pa_is_ram(0x1000,0x4000));
    assert(loongarch_pa_is_ram(0x8fff,1));
    assert(!loongarch_pa_is_ram(0x8fff,2));
    assert(!loongarch_pa_is_ram(0x9000,1));
    assert(!loongarch_pa_is_ram(UINT64_MAX,2));
    assert(!loongarch_pa_is_ram(0x1000,UINT64_MAX));
    assert(!loongarch_pa_is_ram(0x1000,0));
    mapping(va,0x8000); mapping(va+4096,0xa000);
    db_write_bytes(va+4080,32,input);
    assert(errors==0 && syncs==1);
    assert(!memcmp(ram+0x8ff0,input,16));
    assert(!memcmp(ram+0xa000,input+16,16));
    db_read_bytes(va+4080,32,output);
    assert(!memcmp(input,output,32) && errors==0);
    db_read_bytes(DMAP_MIN_ADDRESS+0x8ff0,16,output);
    assert(!memcmp(input,output,16));
    /* A hole in the second page must be caught before the first is written. */
    mapping(va+4096,0x9000); memcpy(saved,ram,sizeof(ram));
    db_write_bytes(va+4080,32,input);
    assert(errors==1 && syncs==1 && !memcmp(saved,ram,sizeof(ram)));
    memset(output,0xff,32); db_read_bytes(va+4080,32,output);
    assert(errors==2);
    for(unsigned i=0;i<32;i++) assert(output[i]==0);
    /* Missing directory, unsupported addresses, and active CPUs. */
    entry(0x1000,va,3,0); memcpy(saved,ram,sizeof(ram));
    db_write_bytes(va,32,input); assert(errors==3);
    db_write_bytes(IO_DMAP_BASE,32,input); assert(errors==4);
    db_write_bytes(UINT64_MAX-3,32,input); assert(errors==5);
    stopped=0; db_write_bytes(DMAP_MIN_ADDRESS+0x8000,32,input);
    assert(errors==6 && syncs==1 && !memcmp(saved,ram,sizeof(ram)));
    stopped=1;
    /* User mappings require a process and use its pmap. */
    db_write_bytes(0x1000,32,input); assert(errors==7);
    struct vmspace vm={{&kernel}}; struct proc process={&vm}; curproc=&process;
    mapping(0x1000,0xa000);
    db_write_bytes(0x1000,32,input); assert(errors==7 && syncs==2);
    db_read_bytes(0x1000,32,output); assert(!memcmp(input,output,32));
    curproc=NULL;
    db_read_bytes(0,0,NULL); db_write_bytes(0,0,NULL);
    assert(errors==7 && syncs==2);
    puts("PASS: debugger RAM bounds, cross-page access and rejected-write preservation");
}
"""
with tempfile.TemporaryDirectory(prefix='loong-ddb-access-') as directory:
    tmp=Path(directory)
    for name in ('sys/param.h','sys/systm.h','sys/proc.h',
                 'machine/db_machdep.h','machine/kcore.h',
                 'ddb/db_access.h','ddb/db_command.h'):
        path=tmp/name; path.parent.mkdir(parents=True,exist_ok=True); path.write_text('')
    for name in ('vmparam.h','pte.h','db_memory.h'):
        (tmp/'machine'/name).symlink_to(machine/'include'/name)
    (tmp/'mock.h').write_text(header)
    (tmp/'test.c').write_text(query+harness)
    binary=tmp/'test'
    subprocess.run([os.environ.get('CC','cc'),'-std=c99','-O2','-Wall','-Wextra','-Werror',
        '-I',str(tmp),'-include',str(tmp/'mock.h'),str(tmp/'test.c'),
        str(machine/'loongarch64/db_memory.c'),str(machine/'loongarch64/db_translate.c'),
        '-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True)
