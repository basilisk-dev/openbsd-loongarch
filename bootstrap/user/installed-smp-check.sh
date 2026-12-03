#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
set -eu
: "${CHECK_HTTP_ROOT:?}"
: "${SMP_SOURCE_SHA256:?}"
expected=${EXPECTED_SMP_CPUS:-4}
case $expected in 2|4) ;; *) exit 1 ;; esac
config=${EXPECTED_KERNEL_CONFIG:-GENERIC.MP}
case $config in GENERIC.MP|DRIVERS|DRIVERS.GPU) ;; *) exit 1 ;; esac
version=$(sysctl -n kern.osversion)
test "${version%#*}" = "$config"
test "$(sysctl -n hw.ncpuonline)" -eq "$expected"
work=$(mktemp -d /tmp/installed-smp.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
ftp -V -o smp-check.c "$CHECK_HTTP_ROOT/smp-check.c"
test "$(sha256 -q smp-check.c)" = "$SMP_SOURCE_SHA256"
cc -O2 -Wall -Wextra -Werror smp-check.c -o smp-check
./smp-check "$expected"
# rc may still be relinking in the background after the login prompt appears.
tries=0
while pgrep -f '^(/bin/ksh )?/usr/libexec/reorder_kernel$' >/dev/null; do
    tries=$((tries+1)); test "$tries" -lt 120; sleep 1
done
test ! -f /usr/share/relink/kernel.tgz
test -s "/usr/share/relink/kernel/$config/Makefile"
sha256 -C /var/db/kernel.SHA256 /bsd
before=$(sha256 -q /bsd)
/usr/libexec/reorder_kernel
sha256 -C /var/db/kernel.SHA256 /bsd
after=$(sha256 -q /bsd)
test "$before" != "$after"
grep 'Kernel has been relinked and is active on next reboot' \
    "/usr/share/relink/kernel/$config/relink.log"
printf 'INSTALLED_SMP_RELINK_OK: %s, %s CPUs, parallel work and randomized relink\n' "$config" "$expected"
