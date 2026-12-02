#!/bin/sh
# Run unmodified upstream library suites on a disposable native world disk.
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin MAKECONF=/etc/world-mk.conf
mount -u -w /
trap 'status=$?; sync; if test "$status" -ne 0; then echo BASE_REGRESS_FAILED: status "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 6291456
# Retained bootstrap roots may only have sd0a/sd1a. Upstream mmap tests
# inspect the whole-disk block devices reported by hw.disknames.
(cd /dev && /bin/sh MAKEDEV all sd1)
test -c /dev/zero
test -c /dev/bpf
test -c /dev/ptyp0
test -b /dev/sd0c
test -b /dev/sd1c
ifconfig lo0 inet 127.0.0.1/8 up
ifconfig lo0 inet6 ::1/128
ifconfig lo0
mkdir -p /var/regress /usr/obj
failed=0
for suite in libc libpthread; do
    cd "/usr/src/regress/lib/$suite"
    make obj
    make cleandir
    log="/var/regress/$suite.log"
    : > "$log"
    status=0
    make -k REGRESS_FULL=yes REGRESS_FAIL_EARLY=no REGRESS_LOG="$log" all || status=$?
    cat "$log"
    if test "$status" -ne 0 || grep -Eq '^(FAIL|XPASS) ' "$log" || ! grep -q '^SUCCESS ' "$log"; then
        echo "BASE_REGRESS_SUITE_FAILED: $suite make_status=$status"
        failed=1
    else
        echo "BASE_REGRESS_SUITE_OK: $suite"
    fi
done
test "$failed" = 0
echo 'BASE_REGRESS_OK: upstream libc and pthread suites finished; inspect logs for skips and expected failures'
sync
/sbin/halt -p
