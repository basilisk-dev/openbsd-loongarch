#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
set -eu
: "${CXX_REBUILD_WORK:?}"
: "${CXX_COMPILER_SHA256:?}"
: "${CXX_CHECK_SHA256:?}"
: "${CHECK_HTTP_ROOT:?}"
work=$CXX_REBUILD_WORK
test "$(machine -a)" = loongarch64
test "$(sha256 -q "$work/clang")" = "$CXX_COMPILER_SHA256"
ftp -V -o "$work/runtime-check.sh" "$CHECK_HTTP_ROOT/runtime-check.sh"
test "$(sha256 -q "$work/runtime-check.sh")" = "$CXX_CHECK_SHA256"
# Repeat qualification immediately before changing the installed runtime.
CC="$work/clang" CXX="$work/clang++" CXX_RUNTIME_DIR="$work/stage/usr/lib" \
    sh "$work/runtime-check.sh"
set -- usr/bin/clang usr/bin/clang++ usr/bin/cc usr/bin/c++ usr/bin/cpp
for library in "$work"/stage/usr/lib/libc++*; do
    test -f "$library"
    installed="usr/lib/${library##*/}"
    test -f "/$installed"
    set -- "$@" "$installed"
done
backup=$(mktemp -d "$work/preinstall.XXXXXXXX")
(cd / && tar -cpf "$backup/original.tar" "$@")
rollback()
{
    result=$?
    if test "$result" -ne 0; then
        echo "Restoring compiler/runtime from $backup/original.tar" >&2
        (cd / && tar -xpf "$backup/original.tar")
    fi
    exit "$result"
}
trap rollback EXIT
for library in "$work"/stage/usr/lib/libc++*; do
    install -c -o root -g bin -m 444 "$library" "/usr/lib/${library##*/}"
    cmp "$library" "/usr/lib/${library##*/}"
done
install -c -o root -g bin -m 555 "$work/clang" /usr/bin/clang
for alias in clang++ cc c++ cpp; do
    ln -f /usr/bin/clang "/usr/bin/$alias"
done
test "$(sha256 -q /usr/bin/cc)" = "$CXX_COMPILER_SHA256"
CC=cc CXX=c++ CXX_RUNTIME_DIR=/usr/lib sh "$work/runtime-check.sh"
cc --version
printf 'CXX_EMUTLS_INSTALLED: compiler and runtime; backup %s\n' "$backup"
