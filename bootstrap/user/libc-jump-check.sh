#!/bin/sh
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin MAKECONF=/etc/world-mk.conf
trap 'status=$?; sync; if test "$status" -ne 0; then echo LIBC_JUMP_FAILED: "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 6291456
/bin/sh /mnt/clang-resource-install.sh
cp -Rp /mnt/arch/. /usr/src/lib/libc/arch/loongarch64/
mkdir -p /tmp/native-tools
mtree -qdef /usr/src/etc/mtree/4.4BSD.dist -p /tmp/native-tools -U
cd /usr/src/lib/libc
make -j 2 all
make NOMAN=yes DESTDIR=/tmp/native-tools install
cd /tmp
for linkage in dynamic static; do
    flags='-Wl,-rpath,/tmp/native-tools/usr/lib'
    define=
    if test "$linkage" = static; then flags=-static; define=-DSTATIC_CHECK; fi
    cc -O2 -fstack-protector-all $flags -L/tmp/native-tools/usr/lib /mnt/sdk-check.c -lm -o /tmp/libc-sdk
    /tmp/libc-sdk
    cc -O2 $flags $define -L/tmp/native-tools/usr/lib /mnt/native-libc-loaded.c -o /tmp/libc-loaded
    /tmp/libc-loaded
    for name in fpu _setjmp setjmp sigsetjmp; do
        cc -O2 $flags -L/tmp/native-tools/usr/lib /mnt/tests/$name.c -lm -o /tmp/jump-fpu
        /tmp/jump-fpu
        echo LIBC_JUMP_FPU_OK:$linkage:$name
    done
done
tar -czf /native-libc-jump.tgz -C /tmp/native-tools usr/lib
printf 'NATIVE_LIBC_OK: rebuilt shared/static libc and FPU jump regressions passed\n'
