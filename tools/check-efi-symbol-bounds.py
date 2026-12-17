#!/usr/bin/env python3
"""Exercise EFI symbol retention bounds with mocked allocation/output services."""
from pathlib import Path
import argparse
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--kernel', type=Path, help='also retain symbols from this real ELF')
args = parser.parse_args()
src = (root/'port/sys/arch/loongarch64/stand/efiboot/loader.c').read_text()
start = src.index('static EFI_STATUS\ncopy_symbols(')
end = src.index('\n/* QEMU', start)
body = src[start:end]
header = (root/'port/sys/arch/loongarch64/include/bootinfo.h').read_text()
limit = next(l for l in header.splitlines() if l.startswith('#define LOONGARCH_BOOTINFO_SYMBOLS_MAX '))
preamble = r'''
#include <assert.h>
#include <elf.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <stddef.h>
typedef void VOID;
typedef uintptr_t UINTN;
typedef uint8_t UINT8;
typedef int EFI_STATUS;
#define EFI_SUCCESS 0
#define EFI_LOAD_ERROR 1
#define EFI_OUT_OF_RESOURCES 2
#define EFI_ERROR(s) ((s)!=0)
#define EfiLoaderData 0
#define roundup(x,n) (((x)+(n)-1)&~((n)-1))
static int fail_alloc, allocations;
static EFI_STATUS allocate(int type,UINTN n,void **p) {
 (void)type; allocations++;
 if(fail_alloc) return EFI_OUT_OF_RESOURCES;
 *p=malloc(n); assert(*p); return EFI_SUCCESS;
}
static void output(void *console,const wchar_t *s) { (void)console;(void)s; }
static struct { EFI_STATUS (*AllocatePool)(int,UINTN,void **); } bs={allocate};
static struct { void (*OutputString)(void *,const wchar_t *); } con={output};
static struct { __typeof__(&bs) BootServices; __typeof__(&con) ConOut; } system_table={&bs,&con};
static __typeof__(&system_table) st=&system_table;
'''
tests = r'''
int main(int argc,char **argv) {
 size_t max=LOONGARCH_BOOTINFO_SYMBOLS_MAX;
 unsigned char *file=calloc(1,max+8); assert(file);
 Elf64_Ehdr *eh=(void *)file;
 eh->e_shoff=sizeof(*eh);eh->e_shnum=3;eh->e_shentsize=sizeof(Elf64_Shdr);
 Elf64_Shdr *sh=(void *)(file+eh->e_shoff);
 size_t headers=roundup(sizeof(*eh)+3*sizeof(*sh),8);
 sh[1].sh_type=SHT_SYMTAB;sh[1].sh_offset=headers;
 sh[1].sh_size=sizeof(Elf64_Sym);sh[1].sh_entsize=sizeof(Elf64_Sym);sh[1].sh_link=2;
 sh[2].sh_type=SHT_STRTAB;sh[2].sh_offset=headers+sizeof(Elf64_Sym);
 void *copy;UINTN length;
 size_t cases[]={16*1024*1024+8,max,max+8};
 for(unsigned int i=0;i<3;i++) {
  sh[2].sh_size=cases[i]-sh[2].sh_offset;allocations=0;
  EFI_STATUS status=copy_symbols(file,cases[i],&copy,&length);
  if(i==2) {assert(status==EFI_LOAD_ERROR);assert(!allocations && !copy && !length);}
  else {assert(status==EFI_SUCCESS && length==cases[i]);assert(allocations==1);free(copy);}
 }
 sh[2].sh_size=8;size_t valid=sh[2].sh_offset+8;
 fail_alloc=1;
 assert(copy_symbols(file,valid,&copy,&length)==EFI_OUT_OF_RESOURCES);
 assert(!copy && !length);fail_alloc=0;
 allocations=0;sh[1].sh_link=3;
 assert(copy_symbols(file,valid,&copy,&length)==EFI_LOAD_ERROR);assert(!allocations);
 sh[1].sh_link=2;sh[2].sh_size=9;
 assert(copy_symbols(file,valid,&copy,&length)==EFI_LOAD_ERROR);assert(!allocations);
 sh[2].sh_size=8;sh[1].sh_entsize=1;
 assert(copy_symbols(file,valid,&copy,&length)==EFI_LOAD_ERROR);assert(!allocations);
 free(file);
 if(argc==2) {
  FILE *f=fopen(argv[1],"rb");assert(f);assert(!fseek(f,0,SEEK_END));
  long n=ftell(f);assert(n>0);rewind(f);file=malloc(n);assert(file);
  assert(fread(file,1,n,f)==(size_t)n);fclose(f);
  assert(copy_symbols(file,n,&copy,&length)==EFI_SUCCESS);
  /* Real symbol tables need not exceed 16 MiB; synthetic cases above
   * exercise that boundary independently of the selected kernel. */
  assert(copy && length>0 && length<=max);
  printf("Actual kernel symbols retained: %lu bytes\n",(unsigned long)length);
  free(copy);free(file);
 }
 puts("EFI symbol bounds: exact limit, oversize, malformed metadata and allocation failure passed");
}
'''
with tempfile.TemporaryDirectory(prefix='efi-symbols-') as directory:
    p=Path(directory)
    (p/'test.c').write_text(preamble+limit+'\n'+body+tests)
    subprocess.run(['cc','-O2','-Wall','-Wextra','-Werror',str(p/'test.c'),'-o',str(p/'test')],check=True)
    subprocess.run([str(p/'test'), *([str(args.kernel)] if args.kernel else [])],check=True)
