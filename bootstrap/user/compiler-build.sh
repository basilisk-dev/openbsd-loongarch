#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/world-mk.conf
mount -u -w /
trap 'status=$?; sync; if test "$status" -ne 0; then printf "COMPILER_BUILD_FAILED: %s\n" "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 6291456
pwd_mkdb -p /etc/master.passwd
mkdir -p /usr/obj /var/run
dev_mkdb
cd /usr/src/gnu/usr.bin/clang
make -j 2 obj
make -j 2 all
printf 'COMPILER_BUILD_OBJECTS_OK: release compiler subtree built in OpenBSD\n'
compiler_obj=$(cd clang && make -V .OBJDIR)
linker_obj=$(cd lld && make -V .OBJDIR)
"$compiler_obj/clang" --version
"$linker_obj/ld.lld" --version
"$compiler_obj/clang" -dumpmachine > /tmp/native-compiler-triple
grep '^loongarch64-.*openbsd' /tmp/native-compiler-triple
cat > /tmp/native-compiler.c <<'C'
#include <stdio.h>
int main(void) { puts("COMPILER_PROGRAM_OK: native Clang and LLD produced a runnable program"); return 0; }
C
"$compiler_obj/clang" --ld-path="$linker_obj/ld.lld" /tmp/native-compiler.c -o /tmp/native-compiler
/tmp/native-compiler
cat > /tmp/native-compiler.cc <<'CXX'
#include <cstdio>
#include <stdexcept>
#include <string>
#include <vector>
int main() {
    std::vector<std::string> words{"native", "LoongArch", "C++"};
    try {
        (void)words.at(words.size());
        return 1;
    } catch (const std::out_of_range&) {
        if (words.at(1) != "LoongArch")
            return 2;
    }
    std::puts("COMPILER_CXX_PROGRAM_OK: native Clang and LLD passed C++ containers and exceptions");
    return 0;
}
CXX
"$compiler_obj/clang" --driver-mode=g++ --ld-path="$linker_obj/ld.lld" \
    -std=c++17 /tmp/native-compiler.cc -o /tmp/native-compiler-cxx
/tmp/native-compiler-cxx
printf 'COMPILER_BUILD_OK: native compiler subtree and linked runtime check passed\n'
sync
/sbin/halt -p
