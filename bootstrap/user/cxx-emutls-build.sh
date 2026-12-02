#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
set -eu
: "${CHECK_HTTP_ROOT:?}"
: "${CXX_COMPILER_SHA256:?}"
: "${CXX_SOURCE_SHA256:?}"
test "$(machine -a)" = loongarch64
# Retain sources, objects and staged libraries for subsequent runtime tests.
if test -n "${CXX_REBUILD_WORK:-}"; then
    work=$CXX_REBUILD_WORK
    test -d "$work/source"
    test "$(sha256 -q "$work/clang")" = "$CXX_COMPILER_SHA256"
else
    work=$(mktemp -d /usr/obj/cxx-emutls.XXXXXXXX)
fi
printf 'CXX_EMUTLS_WORK: %s\n' "$work"
cd "$work"
ftp -V -o clang "$CHECK_HTTP_ROOT/clang"
test "$(sha256 -q clang)" = "$CXX_COMPILER_SHA256"
chmod 755 clang
ln -sf clang clang++
ftp -V -o runtime.tgz "$CHECK_HTTP_ROOT/runtime.tgz"
test "$(sha256 -q runtime.tgz)" = "$CXX_SOURCE_SHA256"
mkdir -p source obj stage
mkdir -p stage/usr/lib
tar -xzf runtime.tgz -C source
rm runtime.tgz
export BSDSRCDIR="$work/source" BSDOBJDIR="$work/obj"
# The private scratch directory is intentionally accessible only by root.
export BUILDUSER=root
for library in libcxxabi libcxx; do
    cd "$BSDSRCDIR/gnu/lib/$library"
    make BUILD_CLANG=yes COMPILER_VERSION=clang obj
    make BUILD_CLANG=yes COMPILER_VERSION=clang CC="$work/clang" \
        CXX="$work/clang++" all
    make BUILD_CLANG=yes COMPILER_VERSION=clang DESTDIR="$work/stage" install
done
printf 'CXX_EMUTLS_BUILT: %s\n' "$work"
CC="$work/clang" CXX="$work/clang++" CXX_RUNTIME_DIR="$work/stage/usr/lib" \
    sh "$BSDSRCDIR/cxx-dlopen-check.sh"
