#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
mount -u -w /
cd /usr/src/sys/arch/loongarch64
make includes
make obj
printf 'KERNEL_ARCH_TRAVERSAL_OK: architecture include and object targets\n'
mkdir -p /usr/obj/kernel-config
config -s /usr/src/sys -b /usr/obj/kernel-config /usr/src/sys/arch/loongarch64/conf/BRINGUP
cd /usr/obj/kernel-config
test -s Makefile
test -s ioconf.c
test -L machine
test "$(readlink machine)" = /usr/src/sys/arch/loongarch64/include
grep -q 'machdep.o' Makefile
grep -q 'vioblk' ioconf.c
# Check generated declarations with the native compiler and target headers.
cc -D_KERNEL -nostdinc -I. -I/usr/src/sys -I/usr/src/sys/arch -c ioconf.c -o ioconf.o
test -s ioconf.o
printf 'NATIVE_KERNEL_CONFIG_OK: release config generated and compiled kernel device declarations\n'
sync
