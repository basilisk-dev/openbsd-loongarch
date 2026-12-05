# LoongArch backend for the OpenBSD release LLVM build.

LIB=	LLVMLoongArchCodeGen
NOPROFILE=

CPPFLAGS+=	-I${.OBJDIR}/../include/llvm/LoongArch \
		-I${LLVM_SRCS}/lib/Target/LoongArch

SRCS+=	LoongArchAsmPrinter.cpp \
	LoongArchDeadRegisterDefinitions.cpp \
	LoongArchExpandAtomicPseudoInsts.cpp \
	LoongArchExpandPseudoInsts.cpp \
	LoongArchFrameLowering.cpp \
	LoongArchInstrInfo.cpp \
	LoongArchISelDAGToDAG.cpp \
	LoongArchISelLowering.cpp \
	LoongArchMCInstLower.cpp \
	LoongArchMergeBaseOffset.cpp \
	LoongArchOptWInstrs.cpp \
	LoongArchRegisterInfo.cpp \
	LoongArchReturnProtectorLowering.cpp \
	LoongArchSelectionDAGInfo.cpp \
	LoongArchSubtarget.cpp \
	LoongArchTargetMachine.cpp \
	LoongArchTargetTransformInfo.cpp

.PATH:	${.CURDIR}/../../../llvm/llvm/lib/Target/LoongArch
