# LoongArch TableGen outputs for the OpenBSD release LLVM build.
.include <bsd.own.mk>
LLVM_SRCS?= ${.CURDIR}/../../../../../llvm/llvm
TABLEGEN_RULES?= ${.CURDIR}/Makefile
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
	rm -f ${HDRS} ${HDRS:S/$/.d/}

LoongArchGenAsmMatcher.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-asm-matcher \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-d ${.TARGET}.d -o ${.TARGET} ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td

LoongArchGenAsmWriter.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-asm-writer \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-d ${.TARGET}.d -o ${.TARGET} ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td

LoongArchGenDAGISel.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-dag-isel \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-d ${.TARGET}.d -o ${.TARGET} ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td

LoongArchGenDisassemblerTables.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-disassembler \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-d ${.TARGET}.d -o ${.TARGET} ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td

LoongArchGenInstrInfo.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-instr-info \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-d ${.TARGET}.d -o ${.TARGET} ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td

LoongArchGenMCPseudoLowering.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-pseudo-lowering \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-d ${.TARGET}.d -o ${.TARGET} ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td

LoongArchGenMCCodeEmitter.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-emitter \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-d ${.TARGET}.d -o ${.TARGET} ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td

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
		-d LoongArchGenRegisterInfo.inc.d -o LoongArchGenRegisterInfo.inc ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td

LoongArchGenSDNodeInfo.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-sd-node-info \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-d ${.TARGET}.d -o ${.TARGET} ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td

LoongArchGenSubtargetInfo.inc: ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td
	${LLVM_TBLGEN} -gen-subtarget \
		-I${LLVM_SRCS}/include -I${LLVM_SRCS}/lib/Target/LoongArch \
		-d ${.TARGET}.d -o ${.TARGET} ${LLVM_SRCS}/lib/Target/LoongArch/LoongArch.td

.include <bsd.obj.mk>

# Track transitive .td includes, not just the top-level LoongArch.td.
# Depending on the rules also bootstraps depfiles for pre-existing outputs.
${HDRS}: ${TABLEGEN_RULES}
.for header in ${HDRS}
.if exists(${.OBJDIR}/${header}.d)
.include "${.OBJDIR}/${header}.d"
.endif
.endfor
