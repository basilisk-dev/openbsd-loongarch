# LoongArch base binary utilities from the release LLVM sources.
.include <bsd.own.mk>
PROG=llvm-strings
BINDIR=/usr/bin
MAN=strings.1
DRIVER_TEMPLATE=No
SRCS=llvm-strings.cpp
LINKS=${BINDIR}/llvm-strings ${BINDIR}/strings
LLVM_SRCS?=${.CURDIR}/../../../llvm/llvm
BUILDFIRST=Opts.inc
CLEANFILES+=Opts.inc
CPPFLAGS+=-I${.OBJDIR}
.PATH: ${LLVM_SRCS}/tools/llvm-strings
Opts.inc: ${LLVM_SRCS}/tools/llvm-strings/Opts.td
	${.OBJDIR}/../llvm-tblgen/llvm-tblgen -gen-opt-parser-defs -I${LLVM_SRCS}/include ${LLVM_SRCS}/tools/llvm-strings/Opts.td -o $@
LLVM_LIBDEPS=LLVM
LDADD+=-L${.OBJDIR}/../libLLVM -lLLVM
.include <bsd.prog.mk>
