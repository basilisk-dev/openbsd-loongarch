#!/bin/sh
set -eu
PATH=/tmp/native-tools/usr/bin:/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/toolchain-mk.conf
ulimit -d 786432
cp -p /mnt/clang /usr/bin/clang
cp -p /mnt/include/machine/*.h /usr/include/machine/
cp -Rp /mnt/src/. /usr/src/
cd /usr/src/lib/librthread
make -j 2 all
make DESTDIR=/tmp/native-tools install
sync
cc -O2 -fPIC -shared /mnt/dynamic-lib.c -Wl,-soname,libthreadtest.so.1.0 \
    -o /tmp/native-tools/usr/lib/libthreadtest.so.1.0
cc -O2 -DNATIVE_SHARED_CHECK /mnt/pthread-check.c \
    -L/tmp/native-tools/usr/lib -Wl,-rpath,/tmp/native-tools/usr/lib \
    -lpthread /tmp/native-tools/usr/lib/libthreadtest.so.1.0 -o /tmp/native-pthread
/tmp/native-pthread
cc -O2 -static /mnt/pthread-check.c /mnt/dynamic-lib.c \
    /tmp/native-tools/usr/lib/libpthread.a -o /tmp/native-static-pthread
/tmp/native-static-pthread
sync
printf 'NATIVE_PTHREAD_OK: native release pthread build and shared/static clients\n'
