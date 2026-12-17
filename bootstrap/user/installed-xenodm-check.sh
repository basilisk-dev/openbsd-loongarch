#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
# Run only in the disposable installed-release acceptance guest.
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/X11R6/bin
# Xsetup_0 starts xconsole, which redirects /dev/console into its window.
# This QEMU fixture uses com0 as its serial console. Keep the host test's
# status stream on the real UART while exercising the unmodified service.
test -c /dev/tty00
exec > /dev/tty00 2>&1
desktop_user_created=no
cleanup()
{
    status=$?
    rcctl stop xenodm || :
    if test "$desktop_user_created" = yes; then
        pkill -u qemudesktop || :
        userdel -r qemudesktop || :
    fi
    test ! -f /var/log/xenodm.log || cat /var/log/xenodm.log
    test ! -f /var/log/Xorg.0.log || cat /var/log/Xorg.0.log
    return "$status"
}
trap cleanup EXIT
test ! -e /etc/X11/xorg.conf
if test "${XENODM_LOGIN:-0}" = 1; then
    ! id qemudesktop >/dev/null 2>&1
    password=$(printf '%s\n' qemudesktoptest | encrypt)
    useradd -m -s /bin/ksh -p "$password" qemudesktop
    desktop_user_created=yes
    test ! -e /home/qemudesktop/.xsession
fi
rcctl -f start xenodm
tries=0
while ! test -S /tmp/.X11-unix/X0; do
    tries=$((tries+1))
    test "$tries" -lt 30
    sleep 1
done
rcctl check xenodm
pgrep -lf 'Xorg|/usr/X11R6/bin/X|xenodm'
# The server's authorization file is supplied by the normal display manager.
ready=no
for tries in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
    auth=$(find /etc/X11/xenodm -type f -name 'A:0-*' | head -1)
    if test -n "$auth" && DISPLAY=:0 XAUTHORITY="$auth" xdpyinfo > /tmp/xenodm-display 2>&1; then
        ready=yes
        break
    fi
    sleep 1
done
# Keep diagnostics concise; the full visual list remains available in the guest.
grep -E '^(name of display|version number|vendor string|X.Org version|number of screens|  dimensions)' /tmp/xenodm-display
test "$ready" = yes
ready=no
for tries in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
    DISPLAY=:0 XAUTHORITY="$auth" xwininfo -root -tree > /tmp/xenodm-windows
    if grep '"xlogin" "Xlogin"' /tmp/xenodm-windows; then ready=yes; break; fi
    sleep 1
done
cat /tmp/xenodm-windows
test "$ready" = yes
printf 'XENODM_GREETER_OK: normal service and X authorization with automatic configuration\n'
if test "${XENODM_LOGIN:-0}" = 1; then
    printf 'XENODM_LOGIN_READY\n'
    ready=no
    for tries in $(jot 60); do
        if pgrep -u qemudesktop -x fvwm >/dev/null &&
            pgrep -u qemudesktop -x xterm >/dev/null; then
            ready=yes
            break
        fi
        sleep 1
    done
    test ! -f /home/qemudesktop/.xsession-errors || cat /home/qemudesktop/.xsession-errors
    test "$ready" = yes
    DISPLAY=:0 XAUTHORITY=/home/qemudesktop/.Xauthority xwininfo -root -tree > /tmp/xenodm-session-windows
    cat /tmp/xenodm-session-windows
    grep '"xterm" "XTerm"' /tmp/xenodm-session-windows
    pgrep -u qemudesktop -lf 'fvwm|xterm'
    printf 'XENODM_SESSION_OK\n'
fi
