#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
set -eu
: "${CHECK_HTTP_ROOT:?}"
: "${SMP_SOURCE_SHA256:?}"
expected=${EXPECTED_SMP_CPUS:-4}
rounds=${SMP_STRESS_ROUNDS:-20}
case $expected in 2|4) ;; *) exit 1 ;; esac
case $rounds in ''|*[!0-9]*) exit 1 ;; esac
test "$rounds" -ge 1 && test "$rounds" -le 1000
version=$(sysctl -n kern.osversion)
test "${version%#*}" = GENERIC.MP
test "$(sysctl -n hw.ncpuonline)" -eq "$expected"
work=$(mktemp -d /usr/obj/smp-stress.XXXXXXXX)
cd "$work"
ftp -V -o smp-check.c "$CHECK_HTTP_ROOT/smp-check.c"
test "$(sha256 -q smp-check.c)" = "$SMP_SOURCE_SHA256"
cc -O2 -Wall -Wextra -Werror smp-check.c -o smp-check
round=1
while test "$round" -le "$rounds"; do
    ./smp-check "$expected"
    printf 'SMP_STRESS_ROUND_OK: %s/%s\n' "$round" "$rounds"
    round=$((round+1))
done
printf 'INSTALLED_SMP_STRESS_OK: %s CPUs, %s rounds\n' "$expected" "$rounds"
