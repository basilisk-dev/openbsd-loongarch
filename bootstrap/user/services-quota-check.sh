#!/bin/sh
set -eu
case $(sysctl -n kern.osversion | cut -d'#' -f1) in
SERVICES|DEBUGGER|GENERIC.MP) ;;
*) echo 'Unsupported kernel configuration for services acceptance' >&2; exit 1 ;;
esac
(cd /dev && sh MAKEDEV vnd0)
vnconfig -l vnd0 | grep 'not in use'
work=$(mktemp -d /home/services-quota.XXXXXXXX)
mounted=no
attached=no
cleanup() {
    if test "$mounted" = yes; then umount "$work/mnt" || return; fi
    if test "$attached" = yes; then vnconfig -u vnd0 || return; fi
    if test "$status" -eq 0; then rm -rf "$work"; else echo "Retained $work"; fi
}
trap 'status=$?; cleanup; exit "$status"' EXIT
trap 'exit 1' HUP INT TERM
cd "$work"
ftp -V -o quota-check.c "$CHECK_HTTP_ROOT/services-quota-check.c"
test "$(sha256 -q quota-check.c)" = 82fd43b067cc57db7ddc8bbef9a31915cc00d3785efeb49df3436ca24930ee12
cc -Wall -Wextra -Werror quota-check.c -o quota-check
mkdir mnt
dd if=/dev/zero of=quota.img bs=1m count=64
vnconfig vnd0 quota.img
attached=yes
printf '/ *\n' | disklabel -wAT- vnd0
newfs /dev/rvnd0a
mount /dev/vnd0a "$work/mnt"
mounted=yes
./quota-check "$work/mnt"
umount "$work/mnt"
mounted=no
fsck_ffs -fn /dev/rvnd0a
vnconfig -u vnd0
attached=no
echo SERVICES_QUOTA_OK
