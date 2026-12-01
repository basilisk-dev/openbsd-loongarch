#!/bin/sh
set -eu
PATH=/tmp/native-tools/usr/bin:/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/toolchain-mk.conf
ulimit -d 786432
cp -p /mnt/clang /usr/bin/clang
cp -p /mnt/include/machine/*.h /usr/include/machine/
cp -Rp /mnt/src/. /usr/src/
cd /usr/src/lib/csu
make -j 2 all
make DESTDIR=/tmp/native-tools install
# Make the driver use the freshly built startup objects for all clients.
cp -p /tmp/native-tools/usr/lib/*crt*.o /usr/lib/
cc -O2 -fstack-protector-all /mnt/sdk-check.c -lm -o /tmp/native-csu-dynamic
/tmp/native-csu-dynamic
cc -O2 -fstack-protector-all -static /mnt/sdk-check.c -lm -o /tmp/native-csu-static
/tmp/native-csu-static
cc -O2 -static /mnt/static-pie-check.c -o /tmp/native-csu-pie
/tmp/native-csu-pie
/tmp/native-csu-pie
sync
printf 'NATIVE_CSU_OK: native startup objects, dynamic and static PIE clients\n'
