OUTPUT_ARCH(loongarch)
ENTRY(_start)
PHDRS {
    phdr PT_PHDR PHDRS FLAGS(4);
    text PT_LOAD FILEHDR PHDRS FLAGS(5);
    data PT_LOAD FLAGS(6);
    tls PT_TLS FLAGS(4);
    note PT_NOTE FLAGS(4);
    pins 0x65a3dbe9 FLAGS(4);
    mutable 0x65a3dbe5 FLAGS(6);
    random 0x65a3dbe6 FLAGS(6);
    ehframe 0x6474e550 FLAGS(4);
}
SECTIONS {
    __executable_start = 0x10000;
    . = __executable_start + SIZEOF_HEADERS;
    .text : { *(.text .text.*) } :text
    .init : { KEEP(*(.init)) } :text
    .fini : { KEEP(*(.fini)) } :text
    _etext = .;
    .rodata : { *(.rodata .rodata.*) } :text
    .gcc_except_table : { *(.gcc_except_table .gcc_except_table.*) } :text
    .eh_frame_hdr : { *(.eh_frame_hdr) } :text :ehframe
    .eh_frame : { KEEP(*(.eh_frame)) } :text
    .note.openbsd.ident : { *(.note.openbsd.ident) } :text :note
    .openbsd.syscalls : { *(.openbsd.syscalls) } :pins
    . = ALIGN(4096);
    .data : { *(.data .data.*) *(.got .got.*) } :data
    .preinit_array : {
        __preinit_array_start = .;
        KEEP(*(.preinit_array))
        __preinit_array_end = .;
    } :data
    .init_array : {
        __init_array_start = .;
        KEEP(*(SORT_BY_INIT_PRIORITY(.init_array.*))) KEEP(*(.init_array))
        __init_array_end = .;
    } :data
    .fini_array : {
        __fini_array_start = .;
        KEEP(*(SORT_BY_INIT_PRIORITY(.fini_array.*))) KEEP(*(.fini_array))
        __fini_array_end = .;
    } :data
    .ctors : { KEEP(*(.ctors)) } :data
    .dtors : { KEEP(*(.dtors)) } :data
    .jcr : { KEEP(*(.jcr)) } :data
    .tdata : { *(.tdata .tdata.*) } :data :tls
    .tbss (NOLOAD) : { *(.tbss .tbss.*) } :data :tls
    .openbsd.randomdata : { *(.openbsd.randomdata) } :data :random
    .openbsd.mutable : { *(.openbsd.mutable) } :data :mutable
    .bss (NOLOAD) : { *(.bss .bss.*) *(COMMON) } :data
    _end = .;
    /DISCARD/ : { *(.comment) *(.note.GNU-stack) }
}
