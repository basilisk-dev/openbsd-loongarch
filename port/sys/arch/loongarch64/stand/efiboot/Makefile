# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
NOMAN=
.if ${MACHINE} == "loongarch64"
PROG=BOOTLOONGARCH64.EFI
BINDIR=/usr/mdec
INSTALL_STRIP=
SRCS=start.S enter.S self_reloc.c loader.c ffs.c efirng.c
S=${.CURDIR}/../../../..
EFIDIR=${S}/stand/efi
.PATH: ${S}/lib/libsa
SRCS+=memcmp.c memcpy.c memmove.c memset.c strchr.c strcmp.c strncmp.c
SRCS+=ufs.c ufs2.c dkcksum.c
.PATH: ${S}/lib/libkern
SRCS+=strlen.c bzero.c
CPPFLAGS+=-nostdinc -D_STANDALONE -I. -I${.CURDIR} -I${S}
CPPFLAGS+=-I${EFIDIR}/include -I${EFIDIR}/include/loongarch64
COPTS+=-march=loongarch64 -mabi=lp64d -mno-relax -mno-lsx -mno-lasx
COPTS+=-ffreestanding -fno-stack-protector -fshort-wchar -fPIC -fno-builtin
COPTS+=-ffunction-sections -fdata-sections -fvisibility=hidden
LDFLAGS=-m elf64loongarch --no-relax -shared -Bsymbolic --gc-sections
LDFLAGS+=--pack-dyn-relocs=none -T ${.CURDIR}/ldscript.loongarch64
OBJCOPY?=objcopy
NM?=nm
PROG.elf=${PROG:S/.EFI/.elf/}
CLEANFILES+=${PROG.elf} ${PROG.elf}.tmp ${PROG.elf}.undef

${PROG}: ${PROG.elf}
	${OBJCOPY} -O binary -j .text -j .data -j .sdata -j .dynamic \
	    -j .dynsym -j .dynstr -j .rela.dyn -j .reloc ${PROG.elf} ${.TARGET}

.include <bsd.prog.mk>

${PROG.elf}: ${OBJS} ${.CURDIR}/ldscript.loongarch64 ${.CURDIR}/Makefile
	${LD} ${LDFLAGS} -o ${.TARGET}.tmp ${OBJS}
	${NM} -u ${.TARGET}.tmp > ${.TARGET}.undef
	test ! -s ${.TARGET}.undef
	@echo NATIVE_EFI_SYMBOLS_OK: no undefined symbols
	mv ${.TARGET}.tmp ${.TARGET}

.if !make(clean) && !make(cleandir) && !make(includes) && !make(obj)
.BEGIN:
	@([ -h machine ] || ln -s ${.CURDIR}/../../../loongarch64/include machine)
.NOPATH: machine
CLEANFILES+=machine
.endif
.else
NOPROG=yes
.include <bsd.prog.mk>
.endif
