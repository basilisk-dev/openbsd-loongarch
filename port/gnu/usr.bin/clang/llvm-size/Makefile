# Release LLVM size utility for the LoongArch kernel and base toolchain.
.include <bsd.own.mk>
PROG=llvm-size
BINDIR=/usr/bin
MAN=
DRIVER_TEMPLATE=Yes
SRCS=llvm-size.cpp
LINKS=${BINDIR}/llvm-size ${BINDIR}/size
LLVM_SRCS?=${.CURDIR}/../../../llvm/llvm
BUILDFIRST=Opts.inc
CLEANFILES+=Opts.inc
CPPFLAGS+=-I${.OBJDIR}
.PATH: ${.CURDIR}/../../../llvm/llvm/tools/llvm-size
Opts.inc: ${LLVM_SRCS}/tools/llvm-size/Opts.td
	${.OBJDIR}/../llvm-tblgen/llvm-tblgen -gen-opt-parser-defs -I${LLVM_SRCS}/include ${LLVM_SRCS}/tools/llvm-size/Opts.td -o $@
LLVM_LIBDEPS=LLVM
LDADD+=-L${.OBJDIR}/../libLLVM -lLLVM
.include <bsd.prog.mk>
