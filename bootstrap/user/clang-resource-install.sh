#!/bin/sh
# Replace bootstrap-only compiler headers on disposable native build roots.
set -eu
cd /usr/src/gnu/usr.bin/clang/include/clang/intrin
version=$(make -V LLVM_V)
case "$version" in ''|*[!0-9]*) echo 'Invalid LLVM resource version' >&2; exit 1;; esac
resource="/usr/lib/clang/$version/include"
temporary=$(mktemp -d /tmp/clang-resource.XXXXXXXX)
trap 'rm -rf "$temporary"' EXIT
mkdir -p "$temporary$resource"
make DESTDIR="$temporary" includes
test -s "$temporary$resource/stdatomic.h"
# The release intentionally uses the system float.h, stddef.h and limits.h.
test ! -e "$temporary$resource/float.h"
test ! -e "$temporary$resource/stddef.h"
test ! -e "$temporary$resource/limits.h"
rm -rf "$resource"
mkdir -p "$resource"
cp -Rp "$temporary$resource/." "$resource/"
printf 'CLANG_RESOURCE_HEADERS_OK: release-selected headers installed\n'
