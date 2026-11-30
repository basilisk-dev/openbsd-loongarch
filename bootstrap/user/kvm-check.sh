#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin
export PATH
/bin/kvm-check
boot=$(dmesg)
case "$boot" in *OpenBSD*LoongArch64*virtio*) ;; *) exit 1;; esac
test "$(ps -p 1 -o comm= | tr -d ' ')" = init
self=$(ps -p $$ -o pid= | tr -d ' ')
test "$self" = "$$"
files=$(fstat -p $$)
test "$(printf '%s\n' "$files" | wc -l | tr -d ' ')" -ge 4
stats=$(vmstat -s)
case "$stats" in *'bytes per page'*) ;; *) exit 1;; esac
printf 'KVM_UTILS_OK: release dmesg, ps, fstat and vmstat\n'
