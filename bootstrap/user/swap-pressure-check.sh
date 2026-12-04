#!/bin/sh
# Run only on a disposable installed guest, with 3 GiB of RAM.
set -eu
: "${CHECK_HTTP_ROOT:?}"
: "${SWAP_SOURCE_SHA256:?}"
test "$(sysctl -n vm.swapencrypt.enable)" = 1
# Avoid competing with the boot-time kernel link during memory pressure.
tries=0
while pgrep -f '^(/bin/ksh )?/usr/libexec/reorder_kernel$' >/dev/null; do
    tries=$((tries+1)); test "$tries" -lt 300; sleep 1
done
test "$(df -Pk /home | awk 'NR==2 {print $4}')" -ge 1228800
work=$(mktemp -d /home/swap-pressure.XXXXXXXX)
active=no
cleanup() {
    if test "$active" = yes; then
        swapctl -d "$work/swapfile" || return
    fi
    rm -rf "$work"
}
trap 'status=$?; cleanup || status=1; exit "$status"' EXIT
trap 'exit 1' HUP INT TERM
cd "$work"
ftp -V -o check.c "$CHECK_HTTP_ROOT/swap-pressure-check.c"
test "$(sha256 -q check.c)" = "$SWAP_SOURCE_SHA256"
cc -O2 -Wall -Wextra -Werror check.c -o check
# Fully allocate the file: sparse swap files are not suitable for this check.
dd if=/dev/zero of=swapfile bs=1m count=1024
chmod 600 swapfile
swapctl -a "$work/swapfile"
active=yes
swapctl -l
ulimit -d 6291456
./check
swapctl -d "$work/swapfile"
active=no
sysctl vm.swapencrypt.enable
echo INSTALLED_SWAP_PRESSURE_OK
