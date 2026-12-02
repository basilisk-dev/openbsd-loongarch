#!/bin/sh
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin MAKECONF=/etc/world-mk.conf
mount -u -w /
trap 'status=$?; sync; if test "$status" -ne 0; then echo NATIVE_LDSO_FAILED: "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 6291456
cp -Rp /mnt/loader/. /usr/src/libexec/ld.so/
mkdir -p /usr/src/regress/libexec/ld.so /var/regress
cp -Rp /mnt/regress/. /usr/src/regress/libexec/ld.so/
cd /usr/src/libexec/ld.so
make obj
make cleandir
make all
make install
object=$(make -V .OBJDIR)
cmp "$object/ld.so" /usr/libexec/ld.so
cmp "$object/ld.so.a" /usr/share/relink/usr/libexec/ld.so.a
echo NATIVE_LDSO_BUILD_OK
cd /usr/src/regress/libexec/ld.so
make obj
make cleandir
log=/var/regress/ldso.log
: > "$log"
status=0
make -k REGRESS_FULL=yes REGRESS_FAIL_EARLY=no REGRESS_LOG="$log" all || status=$?
cat "$log"
if test "$status" -ne 0 || grep -Eq '^(FAIL|XPASS) ' "$log" || ! grep -q '^SUCCESS ' "$log"; then
    exit 1
fi
tar -czf /native-ldso.tgz -C / usr/libexec/ld.so usr/share/relink/usr/libexec/ld.so.a
echo NATIVE_LDSO_REGRESS_OK
sync
