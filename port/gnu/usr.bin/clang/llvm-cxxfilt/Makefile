# LoongArch base binary utilities from the release LLVM sources.
.include <bsd.own.mk>
PROG=llvm-cxxfilt
BINDIR=/usr/bin
MAN=c++filt.1
DRIVER_TEMPLATE=Yes
SRCS=llvm-cxxfilt.cpp
LINKS=${BINDIR}/llvm-cxxfilt ${BINDIR}/c++filt
LLVM_SRCS?=${.CURDIR}/../../../llvm/llvm
BUILDFIRST=Opts.inc
CLEANFILES+=Opts.inc
CPPFLAGS+=-I${.OBJDIR}
.PATH: ${LLVM_SRCS}/tools/llvm-cxxfilt
Opts.inc: ${LLVM_SRCS}/tools/llvm-cxxfilt/Opts.td
	${.OBJDIR}/../llvm-tblgen/llvm-tblgen -gen-opt-parser-defs -I${LLVM_SRCS}/include ${LLVM_SRCS}/tools/llvm-cxxfilt/Opts.td -o $@
LLVM_LIBDEPS=LLVM
LDADD+=-L${.OBJDIR}/../libLLVM -lLLVM
.include <bsd.prog.mk>
