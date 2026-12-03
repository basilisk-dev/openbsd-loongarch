#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
set -eu
: "${CHECK_HTTP_ROOT:?}"
: "${XSERVER_PAYLOAD_SHA256:?}"
test "$(machine -a)" = loongarch64
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/X11R6/bin
work=$(mktemp -d /usr/obj/xenocara-server.XXXXXXXX)
server_pid=
cleanup()
{
    result=$?
    if test -n "$server_pid"; then
        kill "$server_pid" 2>/dev/null || :
        wait "$server_pid" 2>/dev/null || :
    fi
    test ! -f "$work/Xvfb.log" || cat "$work/Xvfb.log"
    if test "$result" -eq 0; then
        rm -rf "$work"
    else
        printf 'XENOCARA_SERVER_DIAGNOSTICS: %s (exit %s)\n' "$work" "$result"
    fi
    return "$result"
}
trap cleanup EXIT
cd "$work"
ftp -V -o payload.tgz "$CHECK_HTTP_ROOT/payload.tgz"
test "$(sha256 -q payload.tgz)" = "$XSERVER_PAYLOAD_SHA256"
tar -xzf payload.tgz
# Only the guest's working source copy is adapted; the host release is pristine.
sh overlay/apply.sh /usr/xenocara
# Keep the release GL/DRI settings. Build the server's font and keyboard tools
# before its native runtime test; the rest of the applications follow later.
for directory in font/util app/bdftopcf app/mkfontscale app/xkbcomp \
    app/xdpyinfo data/xkeyboard-config font xserver; do
    (
        cd "/usr/xenocara/$directory"
        if test -f Makefile.bsd-wrapper; then
            make -f Makefile.bsd-wrapper build
        else
            make build
        fi
    )
    /sbin/ldconfig /usr/X11R6/lib
    printf 'XENOCARA_SERVER_COMPONENT_BUILT: %s\n' "$directory"
done
test -x /usr/X11R6/bin/Xorg
test -x /usr/X11R6/bin/Xvfb
Xorg -version
cd "$work"
cc -O2 -Wall -Wextra -Werror -I/usr/X11R6/include x11-draw-check.c \
    -L/usr/X11R6/lib -Wl,-rpath,/usr/X11R6/lib -lX11 -o draw-check
cc -O2 -Wall -Wextra -Werror -I/usr/X11R6/include glx-draw-check.c \
    -L/usr/X11R6/lib -Wl,-rpath,/usr/X11R6/lib -lGL -lX11 -o glx-check
export DISPLAY=:93
# A private test display, Unix sockets only; no listener on the guest network.
Xvfb "$DISPLAY" -screen 0 1280x800x24 -nolisten tcp -ac > Xvfb.log 2>&1 &
server_pid=$!
ready=no
for attempt in 1 2 3 4 5 6 7 8 9 10; do
    kill -0 "$server_pid"
    if xdpyinfo > display.txt 2>&1; then
        ready=yes
        break
    fi
    sleep 1
done
test "$ready" = yes
cat display.txt
./draw-check
LIBGL_ALWAYS_SOFTWARE=1 ./glx-check
kill "$server_pid"
wait "$server_pid"
server_pid=
printf 'XENOCARA_SERVER_OK: native Xorg build, X11 and GLX pixel roundtrips\n'
