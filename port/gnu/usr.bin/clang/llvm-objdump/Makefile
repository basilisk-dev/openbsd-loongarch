# $OpenBSD: Makefile,v 1.5 2026/05/29 11:18:32 robert Exp $

.include <bsd.own.mk>

PROG=	llvm-objdump
MAN=	llvm-objdump.1
BINDIR=	/usr/bin
LIBEXECDIR=/usr/libexec

DRIVER_TEMPLATE=Yes
DRIVER_NAME=	llvm_objdump

SRCS=	llvm-objdump.cpp \
	SourcePrinter.cpp \
	COFFDump.cpp \
	DXContainerDump.cpp \
	ELFDump.cpp \
	MachODump.cpp \
	OffloadDump.cpp \
	WasmDump.cpp \
	XCOFFDump.cpp

CPPFLAGS+=	-I${.OBJDIR}/../include/llvm-objdump

.PATH:	${.CURDIR}/../../../llvm/llvm/tools/llvm-objdump

LLVM_LIBDEPS=	LLVM

LDADD+= -L ${.OBJDIR}/../libLLVM -lLLVM


.if ${MACHINE_ARCH} == "loongarch64"
LINKS+=	${BINDIR}/llvm-objdump ${BINDIR}/objdump
MLINKS+=	llvm-objdump.1 objdump.1
.endif

.include <bsd.prog.mk>
