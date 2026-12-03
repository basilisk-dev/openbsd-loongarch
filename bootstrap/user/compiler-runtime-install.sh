#!/bin/sh
# Install a completely staged native runtime, preserving existing bootstrap files.
set -eu
test "$#" -eq 1
work=$1
case $work in /usr/obj/compiler-runtime.*) ;; *) exit 1 ;; esac
test -d "$work/stage"
artifacts='usr/lib/libm.a usr/lib/libm_p.a usr/lib/libm.so.10.1
usr/lib/libcompiler_rt.a usr/lib/libc++.a usr/lib/libc++_p.a
usr/lib/libc++.so.13.0 usr/lib/libc++abi.a usr/lib/libc++abi_p.a
usr/lib/libc++abi.so.10.0 usr/libexec/ld.so
usr/share/relink/usr/libexec/ld.so.a'
# A bootstrap root need not already contain profiling or relink archives.
# Require every new artifact, but back up only files that actually existed.
set --
: > "$work/previous-runtime-absent"
for name in $artifacts; do
    if test ! -s "$work/stage/$name"; then
        echo "COMPILER_RUNTIME_INSTALL_FAILED: missing staged $name" >&2
        exit 1
    fi
    if test -f "/$name"; then
        set -- "$@" "$name"
    elif test -e "/$name"; then
        echo "COMPILER_RUNTIME_INSTALL_FAILED: non-file destination $name" >&2
        exit 1
    else
        printf '%s\n' "$name" >> "$work/previous-runtime-absent"
    fi
done
test "$#" -gt 0
for name do
    mkdir -p "$work/previous-runtime/${name%/*}"
    cp -p "/$name" "$work/previous-runtime/$name"
    cmp "/$name" "$work/previous-runtime/$name"
done
for name in $artifacts; do
    mkdir -p "/${name%/*}"
    mode=444
    test "$name" != usr/libexec/ld.so || mode=555
    install -F -o root -g bin -m "$mode" "$work/stage/$name" "/$name"
    cmp "$work/stage/$name" "/$name"
done
printf 'COMPILER_RUNTIME_BUILT: native compiler-rt, libm, C++ libraries and loader installed; backup %s\n' "$work/previous-runtime"
