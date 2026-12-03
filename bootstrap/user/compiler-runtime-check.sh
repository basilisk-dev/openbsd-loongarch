#!/bin/sh
# Check the selected compiler/linker against the installed runtime libraries.
set -eu
test "$#" -eq 2
export COMPILER_CHECK_CC=$1 COMPILER_CHECK_LD=$2
case $COMPILER_CHECK_CC:$COMPILER_CHECK_LD in
/*:/*) ;;
*) echo 'compiler and linker paths must be absolute' >&2; exit 1 ;;
esac
test -x "$COMPILER_CHECK_CC"
test -x "$COMPILER_CHECK_LD"
fixtures=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d /tmp/compiler-runtime.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cat > "$work/cc" <<'SH'
#!/bin/sh
exec "$COMPILER_CHECK_CC" --ld-path="$COMPILER_CHECK_LD" "$@"
SH
cat > "$work/c++" <<'SH'
#!/bin/sh
exec "$COMPILER_CHECK_CC" --driver-mode=g++ --ld-path="$COMPILER_CHECK_LD" "$@"
SH
chmod 700 "$work/cc" "$work/c++"
export CC="$work/cc" CXX="$work/c++" CXX_RUNTIME_DIR=/usr/lib
/bin/sh "$fixtures/mesa-tls-check.sh"
/bin/sh "$fixtures/cxx-dlopen-check.sh"
"$CC" -O2 -Wall -Wextra -Werror "$fixtures/cache-sync-check.c" -o "$work/cache-check"
"$work/cache-check"
printf 'COMPILER_RUNTIME_OK: selected compiler/linker passed TLS, C++ and cache synchronization\n'
