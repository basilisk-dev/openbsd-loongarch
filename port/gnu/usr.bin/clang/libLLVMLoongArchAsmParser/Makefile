# LoongArch backend for the OpenBSD release LLVM build.

LIB=	LLVMLoongArchAsmParser
NOPROFILE=

CPPFLAGS+=	-I${.OBJDIR}/../include/llvm/LoongArch \
		-I${LLVM_SRCS}/lib/Target/LoongArch

SRCS+=	LoongArchAsmParser.cpp

.PATH:	${.CURDIR}/../../../llvm/llvm/lib/Target/LoongArch/AsmParser
