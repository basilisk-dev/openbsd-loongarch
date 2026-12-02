#!/bin/sh
# Validate installed LoongArch base binary utilities with native ELF inputs.
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
if test "${1:-}" = --build; then
    # Tool installation starts using the new strip immediately.
    # Install its shared LLVM dependency before replacing that command.
    (cd /usr/src/gnu/usr.bin/clang/libLLVM && make install)
    /sbin/ldconfig -R
    for tool in llvm-strings llvm-cxxfilt llvm-objcopy llvm-objdump llvm-readobj llvm-symbolizer; do
        cd /usr/src/gnu/usr.bin/clang/$tool
        make obj
        make -j 2 all
        make install
    done
fi
work=$(mktemp -d /tmp/binary-tools.XXXXXXXX)
trap 'rm -rf "$work"' EXIT HUP INT TERM
cd "$work"
cat > probe.c <<'C'
#include <stdio.h>
int probe(void) { return 42; }
int main(void) { puts("LOONGARCH_BINARY_TOOLS"); return probe() != 42; }
C
cc -g -O0 -c probe.c -o probe.o
readelf -h probe.o > header
grep -i 'LoongArch' header
readelf -r probe.o > relocations
grep 'R_LARCH_' relocations
objcopy probe.o copied.o
readelf -r copied.o > copied-relocations
cmp relocations copied-relocations
cc copied.o -o copied
./copied > output
grep '^LOONGARCH_BINARY_TOOLS$' output
objdump -d copied > disassembly
grep '<probe>:' disassembly
# A decoded instruction proves the backend works, beyond recognizing ELF.
grep 'addi.d' disassembly
nm copied > symbols
address=$(awk '$3 == "probe" { print $1; exit }' symbols)
test -n "$address"
addr2line -e copied "$address" > location
grep 'probe.c:2' location
strings copied > text
grep '^LOONGARCH_BINARY_TOOLS$' text
printf '_Z5probev\n' | c++filt > demangled
grep '^probe()$' demangled
objcopy --only-keep-debug copied copied.debug
readelf -S copied.debug > debug-sections
grep '\.debug_info' debug-sections
strip copied
./copied > stripped-output
cmp output stripped-output
printf 'BINARY_TOOLS_OK: native ELF relocations, disassembly, debug lookup, strings, demangling and stripped execution\n'
