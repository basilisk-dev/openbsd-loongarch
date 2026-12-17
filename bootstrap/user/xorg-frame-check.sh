#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
set -eu
: "${CHECK_HTTP_ROOT:?}"
: "${X11_SOURCE_SHA256:?}"
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/X11R6/bin
unset LD_LIBRARY_PATH LD_PRELOAD
test "$(machine -a)" = loongarch64
work=$(mktemp -d /usr/obj/xorg-frame.XXXXXXXX)
cd "$work"
server=
cleanup()
{
    result=$?
    if test -n "$server"; then
        kill "$server" 2>/dev/null || :
        wait "$server" 2>/dev/null || :
    fi
    test ! -f Xorg.log || cat Xorg.log
    test ! -f console.log || cat console.log
    printf 'XORG_FRAME_LOGS: %s\n' "$work"
    return "$result"
}
trap cleanup EXIT
ftp -V -o x11-draw-check.c "$CHECK_HTTP_ROOT/x11-draw-check.c"
test "$(sha256 -q x11-draw-check.c)" = "$X11_SOURCE_SHA256"
cc -O2 -Wall -Wextra -Werror -I/usr/X11R6/include x11-draw-check.c \
    -L/usr/X11R6/lib -Wl,-rpath,/usr/X11R6/lib -lX11 -o draw-check
(cd /dev && sh MAKEDEV ttyC0 wskbd0 wsmouse0)
cat > xorg.conf <<'CONFIG'
Section "ServerFlags"
    Option "AutoAddDevices" "false"
    Option "DontVTSwitch" "true"
EndSection
Section "Device"
    Identifier "framebuffer"
    Driver "wsfb"
    Option "device" "/dev/ttyC0"
EndSection
Section "Monitor"
    Identifier "monitor"
EndSection
Section "Screen"
    Identifier "screen"
    Device "framebuffer"
    Monitor "monitor"
    DefaultDepth 24
EndSection
Section "InputDevice"
    Identifier "keyboard"
    Driver "kbd"
    Option "Protocol" "wskbd"
    Option "Device" "/dev/wskbd0"
EndSection
Section "InputDevice"
    Identifier "mouse"
    Driver "ws"
    Option "Device" "/dev/wsmouse0"
EndSection
Section "ServerLayout"
    Identifier "layout"
    Screen "screen"
    InputDevice "keyboard" "CoreKeyboard"
    InputDevice "mouse" "CorePointer"
EndSection
CONFIG
set -- -config "$work/xorg.conf"
if test "${XORG_AUTOCONFIG:-0}" = 1; then
    test ! -e /etc/X11/xorg.conf
    rm xorg.conf
    set --
fi
export DISPLAY=:94
Xorg "$DISPLAY" vt01 "$@" -logfile "$work/Xorg.log" \
    -noreset -nocursor -nolisten tcp -ac > console.log 2>&1 &
server=$!
ready=no
for n in 1 2 3 4 5 6 7 8 9 10; do
    kill -0 "$server"
    if xdpyinfo > display.txt 2>&1; then ready=yes; break; fi
    sleep 1
done
test "$ready" = yes
if test -n "${GLX_SOURCE_SHA256:-}"; then
    ftp -V -o glx-draw-check.c "$CHECK_HTTP_ROOT/glx-draw-check.c"
    test "$(sha256 -q glx-draw-check.c)" = "$GLX_SOURCE_SHA256"
    cc -O2 -Wall -Wextra -Werror -I/usr/X11R6/include glx-draw-check.c \
        -L/usr/X11R6/lib -Wl,-rpath,/usr/X11R6/lib -lGL -lX11 -o glx-check
    LIBGL_ALWAYS_SOFTWARE=1 ./glx-check
fi
if test -n "${X11_INPUT_SHA256:-}"; then
    ftp -V -o x11-input-check.c "$CHECK_HTTP_ROOT/x11-input-check.c"
    test "$(sha256 -q x11-input-check.c)" = "$X11_INPUT_SHA256"
    cc -O2 -Wall -Wextra -Werror -I/usr/X11R6/include x11-input-check.c \
        -L/usr/X11R6/lib -Wl,-rpath,/usr/X11R6/lib -lX11 -o input-check
    ./input-check
fi
./draw-check --hold
if test "${XORG_AUTOCONFIG:-0}" = 1; then
    printf 'XORG_AUTOCONFIG_OK: default display and input configuration\n'
fi
printf 'XORG_FRAME_OK: wsfb rendering, X11 readback and host scanout acknowledgement\n'
