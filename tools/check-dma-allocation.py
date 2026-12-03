#!/usr/bin/env python3
"""Test real LoongArch DMA allocation functions against fault-injected VM mocks.

This validates allocation/alias ownership, not device DMA or cache coherence.
"""
from pathlib import Path
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
source = (root/'port/sys/arch/loongarch64/loongarch64/bus_dma.c').read_text()
header = (root/'port/sys/arch/loongarch64/include/bus.h').read_text()

def function(name):
    match = re.search(r'\n(int|void)\n' + name + r'\(', source)
    assert match, name
    start = source.index('{', match.start())
    depth = 1
    end = start + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[match.start():end]

structs = ''
for name in ('machine_bus_dma_segment', 'machine_bus_dmamap'):
    match = re.search(r'struct ' + name + r' \{.*?\n\};', header, re.S)
    assert match, name
    structs += match[0] + '\n'
    if name.endswith('segment'):
        structs += 'typedef struct machine_bus_dma_segment bus_dma_segment_t;\n'

preamble = r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>
#include <errno.h>
#include <stdio.h>
#include <sys/types.h>
#define PAGE_SIZE 4096UL
#define NBPG PAGE_SIZE
#define PGSHIFT 12
#define round_page(x) (((x)+PAGE_SIZE-1)&~(PAGE_SIZE-1))
#define MIN(a,b) ((a)<(b)?(a):(b))
#define MAX(a,b) ((a)>(b)?(a):(b))
#define BUS_DMA_COHERENT 1
#define BUS_DMA_NOCACHE 2
#define BUS_DMA_NOWAIT 4
#define BUS_DMA_WAITOK 8
#define BUS_DMA_64BIT 16
#define M_DEVBUF 0
#define M_NOWAIT 1
#define M_WAITOK 2
#define M_ZERO 4
#define UVM_PLA_NOWAIT 1
#define UVM_PLA_WAITOK 2
#define PROT_READ 1
#define PROT_WRITE 2
#define PMAP_NOCACHE 4
#define panic(...) abort()
typedef uintptr_t vaddr_t;
typedef uint64_t paddr_t, bus_addr_t, bus_size_t;
static unsigned char ram[32*PAGE_SIZE];
#define DMAP_MIN_ADDRESS ((uintptr_t)ram)
#define DMAP_MAX_ADDRESS (DMAP_MIN_ADDRESS+sizeof(ram))
#define PHYS_TO_DMAP(pa) (DMAP_MIN_ADDRESS+(pa))
struct vm_page { paddr_t pa; struct vm_page *next; };
struct pglist { struct vm_page *first, *last; };
#define TAILQ_INIT(q) ((q)->first=(q)->last=NULL)
#define TAILQ_FIRST(q) ((q)->first)
#define TAILQ_NEXT(p,f) ((p)->next)
#define TAILQ_INSERT_TAIL(q,p,f) do { (p)->next=NULL; \
 if ((q)->last) (q)->last->next=(p); else (q)->first=(p); (q)->last=(p); } while(0)
#define VM_PAGE_TO_PHYS(p) ((p)->pa)
struct machine_bus_dma_tag { int _flags; paddr_t _low, _high; };
typedef struct machine_bus_dma_tag *bus_dma_tag_t;
typedef struct machine_bus_dmamap *bus_dmamap_t;
static struct { paddr_t ucr_low, ucr_high; } dma_constraint={0,0xffffffff};
static unsigned long bus_dma_high_pages, bus_dma_bounce_pages;
static void atomic_add_long(unsigned long *p, unsigned long n) { *p+=n; }
static int fail_malloc, fail_pages, fail_kva, allocations, pages_live;
static int kva_calls, kva_frees, enters;
static size_t allocation_size;
static void *allocation;
static void *mock_malloc(size_t size, int type, int flags) {
 assert(!allocations); if(fail_malloc) return NULL;
 assert(flags&M_ZERO); allocation_size=size; allocations++;
 return allocation=calloc(1,size);
}
static void mock_free(void *p,int type,size_t size) {
 assert(allocations==1 && p==allocation && size==allocation_size);
 allocations--; free(p);
}
static struct vm_page pages[16];
static int uvm_pglistalloc(size_t size,paddr_t low,paddr_t high,size_t align,
 size_t boundary,struct pglist *q,int nsegments,int flags) {
 assert(!pages_live); assert(flags==UVM_PLA_NOWAIT || flags==UVM_PLA_WAITOK);
 if(fail_pages) return ENOMEM;
 pages_live=size/PAGE_SIZE; assert(pages_live<=16);
 for(int i=0;i<pages_live;i++) {
  pages[i].pa=(2*i+1)*PAGE_SIZE; /* deliberately noncontiguous */
  assert(pages[i].pa>=low && pages[i].pa+PAGE_SIZE-1<=high);
  memset(ram+pages[i].pa,0xa5,PAGE_SIZE);
  TAILQ_INSERT_TAIL(q,&pages[i],pageq);
 }
 return 0;
}
static void uvm_pglistfree(struct pglist *q) {
 int count=0; for(struct vm_page *p=q->first;p;p=p->next) {
  assert(p==&pages[count]); count++;
 }
 assert(count==pages_live); pages_live=0;
}
struct kmem_dyn_mode { int unused; };
static const struct kmem_dyn_mode kd_trylock={0}, kd_waitok={0};
static int kv_any,kp_none;
static void *km_alloc(size_t n,void *v,void *p,const struct kmem_dyn_mode *d) {
 kva_calls++; return fail_kva ? NULL : calloc(1,n);
}
static void km_free(void *v,size_t n,void *a,void *b) { kva_frees++; free(v); }
static void *pmap_kernel(void) { return NULL; }
static void pmap_update(void *p) {}
static void pmap_kenter_pa(vaddr_t v,paddr_t p,int prot) { enters++; }
#define malloc mock_malloc
#define free mock_free
'''
tests = r'''
int main(void) {
 struct machine_bus_dma_tag tag={BUS_DMA_COHERENT,0,UINT64_MAX};
 bus_dmamap_t map=NULL;
 for(int fault=0;fault<3;fault++) {
  bus_dma_high_pages=1; fail_malloc=fault==1; fail_pages=fault==2;
  int err=_dmamap_create(&tag,PAGE_SIZE,2,PAGE_SIZE,0,BUS_DMA_NOWAIT,&map);
  if(fault) assert(err==ENOMEM);
  else {
   assert(!err && pages_live==4 && map->_dm_npages==4);
   for(int i=0;i<4;i++) {
    assert(map->_dm_pages[i]==&pages[i]);
    for(int j=0;j<PAGE_SIZE;j++) assert(ram[pages[i].pa+j]==0);
   }
   assert(!kva_calls && !enters);
   _dmamap_destroy(&tag,map);
  }
  assert(!allocations && !pages_live && !kva_calls && !kva_frees);
 }
 fail_malloc=fail_pages=0; bus_dma_high_pages=0;
 assert(!_dmamap_create(&tag,PAGE_SIZE,1,PAGE_SIZE,0,0,&map));
 assert(!map->_dm_pages); _dmamap_destroy(&tag,map);
 bus_dma_high_pages=1;
 assert(!_dmamap_create(&tag,PAGE_SIZE,1,PAGE_SIZE,0,BUS_DMA_64BIT,&map));
 assert(!map->_dm_pages); _dmamap_destroy(&tag,map);
 assert(_dmamap_create(&tag,0,1,PAGE_SIZE,0,0,&map)==EINVAL);
 bus_dma_segment_t segs[2]={{.ds_addr=PAGE_SIZE,.ds_len=PAGE_SIZE},
                          {.ds_addr=3*PAGE_SIZE,.ds_len=PAGE_SIZE}};
 caddr_t kva;
 assert(!_dmamem_map(&tag,segs,1,PAGE_SIZE,&kva,BUS_DMA_COHERENT|BUS_DMA_NOWAIT));
 assert((uintptr_t)kva==PHYS_TO_DMAP(PAGE_SIZE));
 assert(segs[0]._ds_vaddr==(uintptr_t)kva && segs[0]._ds_coherent);
 _dmamem_unmap(&tag,kva,PAGE_SIZE);
 assert(!kva_calls && !kva_frees);
 assert(!_dmamem_map(&tag,segs,2,2*PAGE_SIZE,&kva,BUS_DMA_NOWAIT));
 assert(kva_calls==1 && enters==2); _dmamem_unmap(&tag,kva,2*PAGE_SIZE);
 assert(kva_frees==1);
 assert(!_dmamem_map(&tag,segs,1,PAGE_SIZE,&kva,BUS_DMA_NOCACHE));
 assert(kva_calls==2 && enters==3); _dmamem_unmap(&tag,kva,PAGE_SIZE);
 fail_kva=1;
 assert(_dmamem_map(&tag,segs,2,2*PAGE_SIZE,&kva,BUS_DMA_NOWAIT)==ENOMEM);
 assert(kva_frees==2 && !allocations && !pages_live);
 puts("DMA allocation: faults, noncontiguous bounce pages, aliases and fallback cleanup passed");
}
'''
body = '\n'.join(function(n) for n in ('_dmamap_create', '_dmamap_destroy',
                                      '_dmamem_map', '_dmamem_unmap'))
with tempfile.TemporaryDirectory(prefix='dma-allocation-') as directory:
    path = Path(directory)
    (path/'check.c').write_text(preamble+structs+body+tests)
    subprocess.run(['cc','-std=gnu11','-Wall','-Wextra','-Werror',
                    '-Wno-unused-parameter','-Wno-unused-but-set-variable',
                    '-Wno-sign-compare','-O2',str(path/'check.c'),'-o',str(path/'check')],check=True)
    subprocess.run([str(path/'check')],check=True)
