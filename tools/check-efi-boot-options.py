#!/usr/bin/env python3
"""Exercise the real EFI boot-option parser with mocked loaded-image metadata."""
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parent.parent
source=(root/'port/sys/arch/loongarch64/stand/efiboot/loader.c').read_text()
start=source.index('static EFI_STATUS\nread_boot_options(')
end=source.index('\n/* Retain',start)
body=source[start:end]
preamble=r'''
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
typedef void VOID;
typedef void *EFI_HANDLE;
typedef uint16_t CHAR16;
typedef size_t UINTN;
typedef int EFI_STATUS;
#define EFI_SUCCESS 0
#define EFI_INVALID_PARAMETER 1
#define EFI_BAD_BUFFER_SIZE 2
#define EFI_UNSUPPORTED 3
#define EFI_ERROR(x) ((x)!=0)
typedef struct { UINTN LoadOptionsSize; VOID *LoadOptions; } EFI_LOADED_IMAGE;
static EFI_LOADED_IMAGE loaded;
static int loaded_guid, protocol_error;
static EFI_STATUS handle(EFI_HANDLE image,int *guid,VOID **out) {
    (void)image; assert(guid==&loaded_guid);
    if(protocol_error) return protocol_error;
    *out=&loaded; return EFI_SUCCESS;
}
static struct { EFI_STATUS (*HandleProtocol)(EFI_HANDLE,int *,VOID **); } bs={handle};
static struct { __typeof__(&bs) BootServices; } system_table={&bs};
static __typeof__(&system_table) st=&system_table;
'''
tests=r'''
int main(void) {
    CHAR16 options[64]; char result[64];
    const char *valid[]={"","-s","-a","-d","-c","-sdc","-a -s -d -c","\t-s\t-d"};
    for(unsigned i=0;i<sizeof(valid)/sizeof(valid[0]);i++) {
        size_t n=strlen(valid[i]);
        for(size_t j=0;j<=n;j++) options[j]=(unsigned char)valid[i][j];
        loaded=(EFI_LOADED_IMAGE){(n+1)*2,options}; memset(result,0,sizeof(result));
        assert(read_boot_options(NULL,result,sizeof(result))==EFI_SUCCESS);
        for(size_t j=0;j<n;j++) assert(result[j]==(valid[i][j]=='\t'?' ':valid[i][j]));
        assert(result[n]==0);
        /* Firmware can supply an exact byte count without a trailing NUL. */
        loaded.LoadOptionsSize=n*2; memset(result,0,sizeof(result));
        assert(read_boot_options(NULL,result,sizeof(result))==EFI_SUCCESS);
        assert(result[n]==0);
    }
    const char *invalid[]={"-z","sd","-s filename","--s"};
    for(unsigned i=0;i<sizeof(invalid)/sizeof(invalid[0]);i++) {
        size_t n=strlen(invalid[i]);
        for(size_t j=0;j<=n;j++) options[j]=invalid[i][j];
        loaded=(EFI_LOADED_IMAGE){(n+1)*2,options};
        assert(read_boot_options(NULL,result,sizeof(result))==EFI_UNSUPPORTED);
    }
    loaded=(EFI_LOADED_IMAGE){2,NULL};
    assert(read_boot_options(NULL,result,sizeof(result))==EFI_INVALID_PARAMETER);
    loaded=(EFI_LOADED_IMAGE){1,options};
    assert(read_boot_options(NULL,result,sizeof(result))==EFI_INVALID_PARAMETER);
    loaded=(EFI_LOADED_IMAGE){sizeof(options),options};
    assert(read_boot_options(NULL,result,sizeof(result))==EFI_BAD_BUFFER_SIZE);
    options[0]='-'; options[1]='s'; options[2]=0; options[3]='d';
    loaded=(EFI_LOADED_IMAGE){8,options};
    assert(read_boot_options(NULL,result,sizeof(result))==EFI_INVALID_PARAMETER);
    options[3]=0;
    assert(read_boot_options(NULL,result,sizeof(result))==EFI_SUCCESS);
    protocol_error=17;
    assert(read_boot_options(NULL,result,sizeof(result))==17);
    puts("PASS: EFI boot flags, termination, capacity and malformed metadata");
}
'''
with tempfile.TemporaryDirectory(prefix='efi-boot-options-') as directory:
    tmp=Path(directory); src=tmp/'check.c'; binary=tmp/'check'
    src.write_text(preamble+'\n'+body+'\n'+tests)
    subprocess.run(['cc','-O2','-Wall','-Wextra','-Werror',str(src),'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True)
