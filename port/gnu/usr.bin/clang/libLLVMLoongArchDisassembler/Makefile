# LoongArch backend for the OpenBSD release LLVM build.

LIB=	LLVMLoongArchDisassembler
NOPROFILE=

CPPFLAGS+=	-I${.OBJDIR}/../include/llvm/LoongArch \
		-I${LLVM_SRCS}/lib/Target/LoongArch

SRCS+=	LoongArchDisassembler.cpp

.PATH:	${.CURDIR}/../../../llvm/llvm/lib/Target/LoongArch/Disassembler
