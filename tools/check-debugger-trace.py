#!/usr/bin/env python3
"""Exercise the real DDB frame walker against synthetic frame/trap records."""
import os
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parent.parent
machine=root/'port/sys/arch/loongarch64'
source=(machine/'loongarch64/db_trace.c').read_text()
source='\n'.join(line for line in source.splitlines() if not line.startswith('#include'))
mock=r'''
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdarg.h>
#include <string.h>
#include <assert.h>
#include <machine/vmparam.h>
#include <machine/loongarchreg.h>
typedef uint64_t vaddr_t;
typedef long db_expr_t;
struct trapframe { uint64_t tf_r[32],tf_era,tf_prmd,tf_estat,tf_badv; } ddb_regs;
#define tf_fp tf_r[22]
#define DB_STGY_PROC 2
char loongarch_exception_return[4];
static unsigned char stack[4096] __attribute__((aligned(16)));
static const vaddr_t base=VM_MIN_KERNEL_ADDRESS+0x10000;
static vaddr_t symbols[16];
static unsigned nsymbols, reads;
static void db_read_bytes(vaddr_t addr,size_t size,void *dst) {
    assert(addr>=base && addr-base<=sizeof(stack) && size<=sizeof(stack)-(addr-base));
    memcpy(dst,stack+(addr-base),size); reads++;
}
static void db_printsym(vaddr_t pc,int strategy,int (*pr)(const char *,...)) {
    (void)pr; assert(strategy==DB_STGY_PROC && nsymbols<16); symbols[nsymbols++]=pc;
}
static int print(const char *fmt,...) { (void)fmt; return 0; }
'''
harness=r'''
static void frame(unsigned offset,uint64_t previous,uint64_t ra) {
    memcpy(stack+offset-16,&previous,8); memcpy(stack+offset-8,&ra,8);
}
static void reset(void) {
    memset(stack,0,sizeof(stack)); memset(&ddb_regs,0,sizeof(ddb_regs));
    nsymbols=reads=0; ddb_regs.tf_era=base+0x800; ddb_regs.tf_fp=base+0x100;
}
int main(void) {
    reset(); frame(0x100,base+0x140,base+0x820); frame(0x140,0,base+0x840);
    db_stack_trace_print(0,0,-1,"",print);
    assert(nsymbols==3 && symbols[0]==base+0x800 && symbols[1]==base+0x820 && symbols[2]==base+0x840);
    reset(); frame(0x100,base+0x100,base+0x820);
    db_stack_trace_print(0,0,-1,"",print); assert(nsymbols==1 && reads==2);
    reset(); ddb_regs.tf_fp++;
    db_stack_trace_print(0,0,-1,"",print); assert(nsymbols==1 && reads==0);
    reset(); frame(0x100,base+0x140,base+0x820);
    db_stack_trace_print(0,0,1,"",print); assert(nsymbols==1);
    reset(); ddb_regs.tf_fp=base+0x400;
    frame(0x400,base+0x700,(vaddr_t)loongarch_exception_return);
    struct trapframe tf={0}; tf.tf_era=base+0x880; tf.tf_fp=base+0x700;
    tf.tf_estat=12UL<<LA_ESTAT_ECODE_SHIFT;
    memcpy(stack+0x400,&tf,sizeof(tf)); frame(0x700,0,base+0x900);
    db_stack_trace_print(0,0,-1,"",print);
    assert(nsymbols==3 && symbols[1]==base+0x880 && symbols[2]==base+0x900);
    nsymbols=reads=0; tf.tf_prmd=3; tf.tf_era=0x2000; tf.tf_fp=0x3000;
    memcpy(stack+0x400,&tf,sizeof(tf));
    db_stack_trace_print(0,0,-1,"",print); assert(nsymbols==1 && reads==3);
    reset(); frame(0x100,base+0x140,base+0x820); frame(0x140,0,base+0x840);
    db_stack_trace_print(base+0x100,1,-1,"",print); assert(nsymbols==2 && symbols[0]==base+0x820);
    reset(); db_stack_trace_print(0,0,-1,"t",print); assert(nsymbols==0 && reads==0);
    puts("PASS: DDB frame chains, trapframes, boundaries, cycles and count limits");
}
'''
with tempfile.TemporaryDirectory(prefix='loong-ddb-trace-') as directory:
    tmp=Path(directory)
    (tmp/'machine').symlink_to(machine/'include',target_is_directory=True)
    (tmp/'test.c').write_text(mock+'\n'+source+'\n'+harness)
    binary=tmp/'test'
    subprocess.run([os.environ.get('CC','cc'),'-std=c99','-O2','-Wall','-Wextra','-Werror',
                    '-I',str(tmp),str(tmp/'test.c'),'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True)
