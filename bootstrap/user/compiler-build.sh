#!/bin/sh
set -eu
jobs=${COMPILER_JOBS:-2}
case $jobs in 1|2|4) ;; *) echo "invalid COMPILER_JOBS" >&2; exit 1 ;; esac
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/world-mk.conf
mount -u -w /
trap 'status=$?; sync; if test "$status" -ne 0; then printf "COMPILER_BUILD_FAILED: %s\n" "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 6291456
pwd_mkdb -p /etc/master.passwd
mkdir -p /usr/obj /var/run
dev_mkdb
if test "${COMPILER_VALIDATE_RETAINED:-0}" = 1; then
    test "${COMPILER_SELF_REBUILD:-0}" = 0
    test "${COMPILER_REBUILD_RUNTIME:-0}" = 0
    command -v machine > /dev/null
    cd /usr/src/gnu/usr.bin/clang
    printf 'COMPILER_RETAINED_OBJECTS_OK: validating retained compiler binaries without rebuilding\n'
else
# bsd.lib.mk invokes these inside command substitution; missing tools can
# otherwise produce an empty archive without failing the library make.
for name in tsort nm mktemp sort join lorder arch; do
    cd /usr/src/usr.bin/$name
    make obj
    make -j "$jobs" NOMAN=yes all
    make NOMAN=yes install
done
for name in tsort nm mktemp sort join lorder sed ar ranlib machine; do
    command -v "$name" > /dev/null
done
printf 'COMPILER_ARCHIVE_TOOLS_OK: native archive-ordering prerequisites installed\n'
/bin/sh /etc/clang-resource-install.sh
cd /usr/src/gnu/usr.bin/clang
make -j "$jobs" obj
if test "${COMPILER_SELF_REBUILD:-0}" = 1; then
    # Consume a completed first-stage native build before removing its objects.
    compiler_obj=$(cd clang && make -V .OBJDIR)
    linker_obj=$(cd lld && make -V .OBJDIR)
    test -x "$compiler_obj/clang"
    test -x "$linker_obj/ld.lld"
    (cd clang && make NOMAN=yes INSTALL_STRIP= install)
    # The release lld maninstall target ignores NOMAN; this bootstrap disk
    # intentionally has no man pages. Install its binary and normal alias.
    (cd lld && make NOMAN=yes INSTALL_STRIP= realinstall)
    ln -f /usr/bin/ld.lld /usr/bin/ld
    cmp "$compiler_obj/clang" /usr/bin/cc
    cmp "$compiler_obj/clang" /usr/bin/c++
    cmp "$linker_obj/ld.lld" /usr/bin/ld
    /usr/bin/cc --version
    /usr/bin/ld --version
    # Older retained compiler roots predate the native world installation.
    # Build the release digest tool rather than requiring a host utility.
    (cd /usr/src/bin/md5 && make obj && make NOMAN=yes all && make NOMAN=yes install)
    sha256 /usr/bin/cc /usr/bin/c++ /usr/bin/ld
    printf 'COMPILER_SELF_HOST_OK: installed exact first-stage native compiler and linker\n'
    make -j "$jobs" cleandir
    find /usr/obj/gnu/usr.bin/clang -type f \( -name '*.o' -o -name '*.a' \) > /tmp/compiler-old-objects
    test ! -s /tmp/compiler-old-objects
    test ! -e "$compiler_obj/clang"
    test ! -e "$linker_obj/ld.lld"
    printf 'COMPILER_CLEAN_OK: compiler objects, archives and executables removed\n'
fi
# Recover only empty archives left by an earlier missing-tool failure, keeping
# all compiled objects and valid archives for the resumed build.
for archive in /usr/src/gnu/usr.bin/clang/lib*/obj/lib*.a; do
    test -f "$archive" || continue
    ar t "$archive" > /tmp/compiler-archive-members
    if test ! -s /tmp/compiler-archive-members; then
        printf 'COMPILER_EMPTY_ARCHIVE: rebuilding %s\n' "$archive"
        rm "$archive"
    fi
done
make -j "$jobs" CC=/usr/bin/cc CXX=/usr/bin/c++ LD=/usr/bin/ld all
printf 'COMPILER_BUILD_OBJECTS_OK: release compiler subtree built in OpenBSD\n'
fi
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
for optimization in 0 2; do
    "$compiler_obj/clang" --ld-path="$linker_obj/ld.lld" -O"$optimization" \
        /etc/rounding-builtin-check.c -o /tmp/rounding-builtin-check
    /tmp/rounding-builtin-check
    "$compiler_obj/clang" --ld-path="$linker_obj/ld.lld" -O"$optimization" -static \
        /etc/rounding-builtin-check.c -o /tmp/rounding-builtin-check-static
    /tmp/rounding-builtin-check-static
done
printf 'COMPILER_ROUNDING_OK: native rounding query/set preserve unrelated FCSR fields\n'
if test "${COMPILER_REBUILD_RUNTIME:-0}" = 1; then
    /bin/sh /etc/compiler-runtime-build.sh "$compiler_obj/clang" "$linker_obj/ld.lld"
fi
/bin/sh /etc/compiler-runtime-check.sh "$compiler_obj/clang" "$linker_obj/ld.lld"
if test "${COMPILER_VALIDATE_RETAINED:-0}" = 1; then
    printf 'COMPILER_VALIDATION_OK: retained compiler binaries and linked runtime check passed\n'
else
    printf 'COMPILER_BUILD_OK: native compiler subtree and linked runtime check passed\n'
fi
if test "${COMPILER_SELF_REBUILD:-0}" = 1; then
    printf 'COMPILER_SELF_REBUILD_OK: clean rebuild with first-stage native compiler passed\n'
fi
sync
/sbin/halt -p
