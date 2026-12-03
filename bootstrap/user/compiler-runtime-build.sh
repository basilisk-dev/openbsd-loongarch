#!/bin/sh
# Rebuild runtime components with the selected native compiler and linker.
set -eu
test "$#" -eq 2
export COMPILER_CHECK_CC=$1 COMPILER_CHECK_LD=$2
case $COMPILER_CHECK_CC:$COMPILER_CHECK_LD in
/*:/*) ;;
*) exit 1 ;;
esac
test -x "$COMPILER_CHECK_CC"
test -x "$COMPILER_CHECK_LD"
# An object-tree clang resolves its default resource directory relative to
# its executable, outside the installed release headers. Select the release
# resource directory explicitly while using the newly rebuilt executable.
version=$(cd /usr/src/gnu/usr.bin/clang/include/clang/intrin && make -V LLVM_V)
case $version in ''|*[!0-9]*) exit 1 ;; esac
export COMPILER_CHECK_RESOURCE=/usr/lib/clang/$version
test -s "$COMPILER_CHECK_RESOURCE/include/unwind.h"
printf '#include <unwind.h>\n' | "$COMPILER_CHECK_CC" \
    -resource-dir "$COMPILER_CHECK_RESOURCE" -x c -fsyntax-only -
jobs=${COMPILER_JOBS:-2}
case $jobs in 1|2|4) ;; *) exit 1 ;; esac
work=$(mktemp -d /usr/obj/compiler-runtime.XXXXXXXX)
printf 'COMPILER_RUNTIME_WORK: %s\n' "$work"
mkdir -p "$work/bin" "$work/obj" "$work/stage/usr/lib" \
    "$work/stage/usr/bin" "$work/stage/usr/share/man/man1" \
    "$work/stage/usr/share/man/man3" \
    "$work/stage/sbin" "$work/stage/usr/share/man/man8" \
    "$work/stage/usr/libexec" "$work/stage/usr/share/relink/usr/libexec"
cat > "$work/bin/cc" <<'SH'
#!/bin/sh
for argument do
    case $argument in
    -c|-S|-E|-fsyntax-only)
        exec "$COMPILER_CHECK_CC" -resource-dir "$COMPILER_CHECK_RESOURCE" "$@" ;;
    esac
done
exec "$COMPILER_CHECK_CC" -resource-dir "$COMPILER_CHECK_RESOURCE" --ld-path="$COMPILER_CHECK_LD" "$@"
SH
cat > "$work/bin/c++" <<'SH'
#!/bin/sh
for argument do
    case $argument in
    -c|-S|-E|-fsyntax-only)
        exec "$COMPILER_CHECK_CC" -resource-dir "$COMPILER_CHECK_RESOURCE" --driver-mode=g++ "$@" ;;
    esac
done
exec "$COMPILER_CHECK_CC" -resource-dir "$COMPILER_CHECK_RESOURCE" --driver-mode=g++ --ld-path="$COMPILER_CHECK_LD" "$@"
SH
chmod 700 "$work/bin/cc" "$work/bin/c++"
export BSDSRCDIR=/usr/src BSDOBJDIR="$work/obj" BUILDUSER=root
for component in gnu/lib/libcompiler_rt lib/libm gnu/lib/libcxxabi gnu/lib/libcxx libexec/ld.so; do
    cd "$BSDSRCDIR/$component"
    make BUILD_CLANG=yes COMPILER_VERSION=clang obj
    make -j "$jobs" BUILD_CLANG=yes COMPILER_VERSION=clang \
        CC="$work/bin/cc" CXX="$work/bin/c++" LD="$COMPILER_CHECK_LD" all
    make BUILD_CLANG=yes COMPILER_VERSION=clang DESTDIR="$work/stage" install
done
/bin/sh /etc/compiler-runtime-install.sh "$work"
