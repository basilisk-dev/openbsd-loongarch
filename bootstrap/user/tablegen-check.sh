#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin
export PATH
mount -u -w /
llvm-min-tblgen --version
llvm-min-tblgen -gen-vt /etc/ValueTypes.td -o /tmp/GenVT.inc
# Exercise real generation, then repeat and compare its deterministic output.
test "$(wc -c < /tmp/GenVT.inc | tr -d ' ')" -gt 1000
case "$(cat /tmp/GenVT.inc)" in *i64*f64*) ;; *) exit 1;; esac
llvm-min-tblgen -gen-vt /etc/ValueTypes.td -o /tmp/GenVT.again
cmp /tmp/GenVT.inc /tmp/GenVT.again
printf 'def Broken : MissingClass;\n' > /tmp/invalid.td
if llvm-min-tblgen /tmp/invalid.td -o /tmp/invalid.out; then exit 1; fi
rm /tmp/GenVT.inc /tmp/GenVT.again /tmp/invalid.td
# Exercise every generator needed by the LoongArch native backend.
ulimit -d 262144
llvm-tblgen --version
for mode in asm-matcher asm-writer dag-isel disassembler instr-info pseudo-lowering emitter register-info sd-node-info subtarget; do
    llvm-tblgen -gen-$mode -I/etc/llvm/include -I/etc/llvm/LoongArch /etc/llvm/LoongArch/LoongArch.td -o /tmp/$mode.inc
    test -s /tmp/$mode.inc
    printf 'TABLEGEN_BACKEND: %s\n' "$mode"
done
test -n "$(sed -n '/GET_REGINFO_ENUM/p' /tmp/register-info.inc)"
for part in Enums Header MCDesc TargetDesc; do
    test -s /tmp/register-info$part.inc
done
test -n "$(sed -n '/GET_INSTRINFO_ENUM/p' /tmp/instr-info.inc)"
llvm-tblgen -gen-vt /etc/ValueTypes.td -o /tmp/full-GenVT.inc
llvm-min-tblgen -gen-vt /etc/ValueTypes.td -o /tmp/min-GenVT.inc
cmp /tmp/full-GenVT.inc /tmp/min-GenVT.inc
rm /tmp/*.inc
printf 'TABLEGEN_FULL_OK: all ten native LoongArch backend generators\n'
sync
printf 'TABLEGEN_OK: native LLVM generation, deterministic output and invalid-input rejection\n'
