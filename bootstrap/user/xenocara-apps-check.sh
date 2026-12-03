#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/X11R6/bin
test "$(machine -a)" = loongarch64
for directory in data/bitmaps app data driver util doc; do
    (
        cd "/usr/xenocara/$directory"
        if test -f Makefile.bsd-wrapper; then
            make -f Makefile.bsd-wrapper build
        else
            make build
        fi
    )
    /sbin/ldconfig /usr/X11R6/lib
    printf 'XENOCARA_APPS_COMPONENT_BUILT: %s\n' "$directory"
done
work=$(mktemp -d /usr/obj/xenocara-apps.XXXXXXXX)
cd "$work"
server=
cleanup()
{
    result=$?
    if test -n "$server"; then
        kill "$server" 2>/dev/null || :
        wait "$server" 2>/dev/null || :
    fi
    test ! -f Xvfb.log || cat Xvfb.log
    printf 'XENOCARA_APPS_LOGS: %s\n' "$work"
    return "$result"
}
trap cleanup EXIT
export DISPLAY=:93
Xvfb "$DISPLAY" -screen 0 1280x800x24 -nolisten tcp -ac > Xvfb.log 2>&1 &
server=$!
ready=no
for n in 1 2 3 4 5 6 7 8 9 10; do
    if xdpyinfo > display.txt 2>&1; then ready=yes; break; fi
    sleep 1
done
test "$ready" = yes
LIBGL_ALWAYS_SOFTWARE=1 glxinfo -B
xterm -e /bin/sh -c 'printf "XTERM_CHILD_OK\n" > xterm-child.txt'
test "$(cat xterm-child.txt)" = XTERM_CHILD_OK
printf 'XENOCARA_APPS_OK: applications, data, drivers, utilities, docs, GLX info and xterm child\n'
