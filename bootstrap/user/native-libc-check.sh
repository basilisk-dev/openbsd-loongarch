#!/bin/sh
set -eu
PATH=/tmp/native-tools/usr/bin:/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/toolchain-mk.conf
ulimit -d 786432
cp -p /mnt/grep /usr/bin/grep
ln -sf grep /usr/bin/egrep
cp -p /mnt/clang /usr/bin/clang
cp -p /mnt/include/machine/*.h /usr/include/machine/
cp -Rp /mnt/src/. /usr/src/
cd /usr/src/usr.bin/ctags
make -j 2 all
make DESTDIR=/tmp/native-tools install
mkdir -p /tmp/native-tools/var/db
cd /usr/src/lib/libc
make -j 2 all
make DESTDIR=/tmp/native-tools install
sync
cc -O2 -fstack-protector-all /mnt/sdk-check.c \
    -L/tmp/native-tools/usr/lib -Wl,-rpath,/tmp/native-tools/usr/lib \
    -lm -o /tmp/native-libc-sdk
/tmp/native-libc-sdk
cc -O2 /mnt/libc-loaded.c -L/tmp/native-tools/usr/lib \
    -Wl,-rpath,/tmp/native-tools/usr/lib -o /tmp/native-libc-loaded
/tmp/native-libc-loaded
cc -O2 -fstack-protector-all -static /mnt/sdk-check.c \
    -L/tmp/native-tools/usr/lib -lm -o /tmp/native-libc-static-sdk
/tmp/native-libc-static-sdk
cc -O2 -static -DSTATIC_CHECK /mnt/libc-loaded.c \
    -L/tmp/native-tools/usr/lib -o /tmp/native-libc-static-check
/tmp/native-libc-static-check
sync
printf 'NATIVE_LIBC_OK: native release libc build, install and shared/static clients\n'
