/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <link.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <string.h>
#include <err.h>
int main(int argc, char **argv)
{
    Elf_Ehdr eh;
    int interp = 0, loads = 0, relro = 0;
    if (argc != 3 || (strcmp(argv[1], "static") && strcmp(argv[1], "dynamic")))
        errx(1, "usage: elf-file-check static|dynamic file");
    int fd = open(argv[2], O_RDONLY);
    if (fd == -1) err(1, "open %s", argv[2]);
    if (pread(fd, &eh, sizeof(eh), 0) != sizeof(eh) ||
        memcmp(eh.e_ident, ELFMAG, SELFMAG) || eh.e_ident[EI_CLASS] != ELFCLASS64 ||
        eh.e_ident[EI_DATA] != ELFDATA2LSB || eh.e_ident[EI_OSABI] != ELFOSABI_OPENBSD ||
        eh.e_machine != 258 || eh.e_type != ET_DYN ||
        eh.e_phentsize != sizeof(Elf_Phdr) || !eh.e_phnum || eh.e_phnum > 128)
        errx(1, "invalid OpenBSD LoongArch PIE header: %s", argv[2]);
    for (int i = 0; i < eh.e_phnum; ++i) {
        Elf_Phdr ph;
        if (pread(fd, &ph, sizeof(ph), eh.e_phoff + i*sizeof(ph)) != sizeof(ph))
            errx(1, "cannot read program header");
        if (ph.p_type == PT_LOAD) {
            if ((ph.p_flags & (PF_W|PF_X)) == (PF_W|PF_X))
                errx(1, "writable executable segment");
            loads++;
        }
        if (ph.p_type == PT_GNU_RELRO && ph.p_memsz) relro++;
        if (ph.p_type == PT_INTERP) {
            char path[sizeof("/usr/libexec/ld.so")];
            if (ph.p_filesz != sizeof(path) ||
                pread(fd, path, sizeof(path), ph.p_offset) != sizeof(path) ||
                memcmp(path, "/usr/libexec/ld.so", sizeof(path)))
                errx(1, "incorrect interpreter");
            interp++;
        }
    }
    if (!loads || !relro || interp != (strcmp(argv[1], "dynamic") == 0))
        errx(1, "incorrect PIE segment layout: %s", argv[2]);
    close(fd);
    printf("NATIVE_ELF_OK: %s PIE %s\n", argv[1], argv[2]);
    return 0;
}
