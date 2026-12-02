# LoongArch TableGen outputs for the OpenBSD release LLVM build.
.include <bsd.own.mk>
LLVM_SRCS?= ${.CURDIR}/../../../../../llvm/llvm
LLVM_TBLGEN?= ${.OBJDIR}/../../../llvm-tblgen/llvm-tblgen

HDRS= LoongArchGenAsmMatcher.inc \
	LoongArchGenAsmWriter.inc \
	LoongArchGenDAGISel.inc \
	LoongArchGenDisassemblerTables.inc \
	LoongArchGenInstrInfo.inc \
	LoongArchGenMCPseudoLowering.inc \
	LoongArchGenMCCodeEmitter.inc \
	LoongArchGenRegisterInfo.inc \
	LoongArchGenSDNodeInfo.inc \
	LoongArchGenSubtargetInfo.inc
all: ${HDRS}
install:
	@# Generated compiler-internal headers are not installed.
clean cleandir:
	rm -f ${HDRS}

LoongArchGenAsmMatcher.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-asm-matcher \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-o ${.TARGET} ${.ALLSRC}

LoongArchGenAsmWriter.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-asm-writer \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-o ${.TARGET} ${.ALLSRC}

LoongArchGenDAGISel.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-dag-isel \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-o ${.TARGET} ${.ALLSRC}

LoongArchGenDisassemblerTables.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-disassembler \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-o ${.TARGET} ${.ALLSRC}

LoongArchGenInstrInfo.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-instr-info \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-o ${.TARGET} ${.ALLSRC}

LoongArchGenMCPseudoLowering.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-pseudo-lowering \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-o ${.TARGET} ${.ALLSRC}

LoongArchGenMCCodeEmitter.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-emitter \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-o ${.TARGET} ${.ALLSRC}

.PHONY: register-tables
REGHDRS= LoongArchGenRegisterInfoEnums.inc LoongArchGenRegisterInfoHeader.inc \
    LoongArchGenRegisterInfoMCDesc.inc LoongArchGenRegisterInfoTargetDesc.inc
HDRS+= ${REGHDRS}
all: ${REGHDRS}
# One generator invocation writes all five files. Always visit it so removal of
# a side output is repaired even when the primary header remains up to date.
LoongArchGenRegisterInfo.inc ${REGHDRS}: register-tables
	@test -s ${.TARGET}
# Preserve unchanged primary and side outputs during resumed builds.
register-tables:
	${LLVM_TBLGEN} -write-if-changed -gen-register-info \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-o LoongArchGenRegisterInfo.inc ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td

LoongArchGenSDNodeInfo.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-sd-node-info \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-o ${.TARGET} ${.ALLSRC}

LoongArchGenSubtargetInfo.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-subtarget \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-o ${.TARGET} ${.ALLSRC}

.include <bsd.obj.mk>
