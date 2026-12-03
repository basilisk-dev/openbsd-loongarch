#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
set -eu
: "${LLVM_CACHE_WORK:?}"
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/X11R6/bin
unset LD_PRELOAD LD_LIBRARY_PATH
cd "$LLVM_CACHE_WORK"
test -s libLLVM.so.10.0
test -s clear_cache.o
test -x glx-check
backup=$(mktemp -d "$LLVM_CACHE_WORK/preinstall.XXXXXXXX")
cp -p /usr/lib/libLLVM.so.10.0 "$backup/libLLVM.so.10.0"
cp -p /usr/lib/libcompiler_rt.a "$backup/libcompiler_rt.a"
cp -p /usr/lib/libcompiler_rt.a libcompiler_rt.a
ar r libcompiler_rt.a clear_cache.o
ranlib libcompiler_rt.a
server=
installed=no
passed=no
cleanup()
{
    result=$?
    if test -n "$server"; then
        kill "$server" 2>/dev/null || :
        wait "$server" 2>/dev/null || :
    fi
    test ! -f Xvfb-installed.log || cat Xvfb-installed.log
    if test "$installed" = yes && test "$passed" != yes; then
        install -F -m 444 "$backup/libLLVM.so.10.0" /usr/lib/libLLVM.so.10.0
        install -F -m 444 "$backup/libcompiler_rt.a" /usr/lib/libcompiler_rt.a
        /sbin/ldconfig /usr/X11R6/lib
        printf 'LLVM_CACHE_INSTALL_ROLLED_BACK: %s\n' "$backup"
    fi
    return "$result"
}
trap cleanup EXIT
installed=yes
install -F -m 444 libLLVM.so.10.0 /usr/lib/libLLVM.so.10.0
install -F -m 444 libcompiler_rt.a /usr/lib/libcompiler_rt.a
/sbin/ldconfig /usr/X11R6/lib
cc -O2 -Wall -Wextra -Werror cache-sync-check.c -o cache-sync-installed
./cache-sync-installed
export DISPLAY=:93
Xvfb "$DISPLAY" -screen 0 1280x800x24 -nolisten tcp -ac > Xvfb-installed.log 2>&1 &
server=$!
ready=no
for n in 1 2 3 4 5 6 7 8 9 10; do
    if xdpyinfo > display-installed.txt 2>&1; then ready=yes; break; fi
    sleep 1
done
test "$ready" = yes
LIBGL_ALWAYS_SOFTWARE=1 ./glx-check
sha256 /usr/lib/libLLVM.so.10.0 /usr/lib/libcompiler_rt.a
passed=yes
printf 'LLVM_CACHE_INSTALL_OK: native code rewrites and GLX, rollback in %s\n' "$backup"
