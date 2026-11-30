OUTPUT_ARCH(loongarch)
ENTRY(_start)
PHDRS {
    text PT_LOAD FLAGS(5);
    data PT_LOAD FLAGS(6);
    note PT_NOTE FLAGS(4);
    pins 0x65a3dbe9 FLAGS(4);
}
SECTIONS {
    . = 0x10000;
    .text : { *(.text.entry) *(.text .text.*) } :text
    .rodata : { *(.rodata .rodata.*) } :text
    .note.openbsd.ident : { *(.note.openbsd.ident) } :text :note
    .openbsd.syscalls : { *(.openbsd.syscalls) } :pins
    . = ALIGN(4096);
    .data : { *(.data .data.*) *(.got .got.*) } :data
    .bss (NOLOAD) : { *(.bss .bss.*) } :data
    _end = .;
    /DISCARD/ : { *(.comment) *(.note.GNU-stack) }
}
