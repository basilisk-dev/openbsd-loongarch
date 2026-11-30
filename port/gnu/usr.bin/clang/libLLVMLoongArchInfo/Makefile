# LoongArch backend for the OpenBSD release LLVM build.

LIB=	LLVMLoongArchInfo
NOPROFILE=

CPPFLAGS+=	-I${.OBJDIR}/../include/llvm/LoongArch \
		-I${LLVM_SRCS}/lib/Target/LoongArch

SRCS+=	LoongArchTargetInfo.cpp

.PATH:	${.CURDIR}/../../../llvm/llvm/lib/Target/LoongArch/TargetInfo
