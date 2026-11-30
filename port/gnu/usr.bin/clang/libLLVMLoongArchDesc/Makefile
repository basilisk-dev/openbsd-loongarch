# LoongArch backend for the OpenBSD release LLVM build.

LIB=	LLVMLoongArchDesc
NOPROFILE=

CPPFLAGS+=	-I${.OBJDIR}/../include/llvm/LoongArch \
		-I${LLVM_SRCS}/lib/Target/LoongArch

SRCS+=	LoongArchAsmBackend.cpp \
	LoongArchBaseInfo.cpp \
	LoongArchELFObjectWriter.cpp \
	LoongArchELFStreamer.cpp \
	LoongArchInstPrinter.cpp \
	LoongArchMCAsmInfo.cpp \
	LoongArchMCCodeEmitter.cpp \
	LoongArchMCTargetDesc.cpp \
	LoongArchMatInt.cpp \
	LoongArchTargetStreamer.cpp

.PATH:	${.CURDIR}/../../../llvm/llvm/lib/Target/LoongArch/MCTargetDesc
