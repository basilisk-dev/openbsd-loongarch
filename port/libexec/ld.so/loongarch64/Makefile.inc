# LoongArch64 loader: no FP/vector register use before the program starts.
CFLAGS += -fPIC -fno-emulated-tls -Xclang -no-implicit-float
CFLAGS += -fno-vectorize -fno-slp-vectorize
AFLAGS += -D_STANDALONE
LD_SCRIPT = ${.CURDIR}/${MACHINE_CPU}/ld.script
STACK_PROTECTOR=
RELATIVE_RELOC=R_LARCH_RELATIVE
