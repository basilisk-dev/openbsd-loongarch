OUTPUT_ARCH(loongarch)
ENTRY(_start)
PHDRS {
    phdr PT_PHDR PHDRS FLAGS(4);
    ehframe PT_GNU_EH_FRAME FLAGS(4);
    interp PT_INTERP FLAGS(4);
    text PT_LOAD FILEHDR PHDRS FLAGS(5);
    data PT_LOAD FLAGS(6);
    dynamic PT_DYNAMIC FLAGS(6);
    relro PT_GNU_RELRO FLAGS(4);
    tls PT_TLS FLAGS(4);
    note PT_NOTE FLAGS(4);
    pins 0x65a3dbe9 FLAGS(4);
    mutable 0x65a3dbe5 FLAGS(6);
    random 0x65a3dbe6 FLAGS(6);
}
SECTIONS {
    __executable_start = DEFINED(PIE_BASE) ? PIE_BASE : 0x10000;
    . = __executable_start + SIZEOF_HEADERS;
    .interp : { *(.interp) } :text :interp
    .dynsym : { *(.dynsym) } :text
    .dynstr : { *(.dynstr) } :text
    .hash : { *(.hash) } :text
    .gnu.hash : { *(.gnu.hash) } :text
    .rela.dyn : { *(.rela.dyn) } :text
    .rela.plt : { *(.rela.plt) } :text
    .plt : { *(.plt) } :text
    .text : { *(.text .text.*) } :text
    .init : { KEEP(*(.init)) } :text
    .fini : { KEEP(*(.fini)) } :text
    _etext = .;
    .rodata : { *(.rodata .rodata.*) } :text
    .eh_frame_hdr : { *(.eh_frame_hdr) } :text :ehframe
    .eh_frame : { KEEP(*(.eh_frame)) } :text
    .note.openbsd.ident : { *(.note.openbsd.ident) } :text :note
    .openbsd.syscalls : { *(.openbsd.syscalls) } :pins
    . = ALIGN(4096);
    .dynamic : { *(.dynamic) } :data :dynamic :relro
    .data.rel.ro : { *(.data.rel.ro .data.rel.ro.*) } :data :relro
    .got : { *(.got .got.*) } :data :relro
    .preinit_array : {
        __preinit_array_start = .;
        KEEP(*(.preinit_array))
        __preinit_array_end = .;
    } :data :relro
    .init_array : {
        __init_array_start = .;
        KEEP(*(SORT_BY_INIT_PRIORITY(.init_array.*))) KEEP(*(.init_array))
        __init_array_end = .;
    } :data :relro
    .fini_array : {
        __fini_array_start = .;
        KEEP(*(SORT_BY_INIT_PRIORITY(.fini_array.*))) KEEP(*(.fini_array))
        __fini_array_end = .;
    } :data :relro
    .ctors : { KEEP(*(.ctors)) } :data :relro
    .dtors : { KEEP(*(.dtors)) } :data :relro
    .jcr : { KEEP(*(.jcr)) } :data :relro
    .openbsd.randomdata : { *(.openbsd.randomdata) } :data :relro :random
    .relro_pad : { . = ALIGN(4096); } :data :relro
    __data_start = .;
    .data : { *(.data .data.*) } :data
    .tdata : { *(.tdata .tdata.*) } :data :tls
    .tbss (NOLOAD) : { *(.tbss .tbss.*) } :data :tls
    . = ALIGN(4096);
    .openbsd.mutable : { *(.openbsd.mutable) } :data :mutable
    . = ALIGN(4096);
    .bss (NOLOAD) : { *(.bss .bss.*) *(COMMON) } :data
    _end = .;
    /DISCARD/ : { *(.comment) *(.note.GNU-stack) }
}
