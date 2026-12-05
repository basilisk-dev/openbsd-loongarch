#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/world-mk.conf
trap 'status=$?; sync; if test "$status" -ne 0; then echo DNS_REBUILD_FAILED: status "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 6291456
/sbin/ifconfig lo0 inet 127.0.0.1 up
/sbin/ifconfig lo0
for program in nsd unbound; do
    cd /usr/src/usr.sbin/$program
    # The wrapper clean target removes config.status as well as objects.
    make -f Makefile.bsd-wrapper clean
    make -f Makefile.bsd-wrapper config
    obj=$(make -f Makefile.bsd-wrapper -V .OBJDIR)
    grep -q '^/\* #undef NONBLOCKING_IS_BROKEN \*/' "$obj/config.h"
    printf 'DNS_CONFIGURE_OK: %s\n' "$program"
    make -f Makefile.bsd-wrapper -j 4 all
    grep -q '^/\* #undef NONBLOCKING_IS_BROKEN \*/' "$obj/config.h"
    make -f Makefile.bsd-wrapper install
    printf 'DNS_INSTALL_OK: %s\n' "$program"
done
/usr/sbin/nsd-checkconf /var/nsd/etc/nsd.conf
/usr/sbin/unbound-checkconf /var/unbound/etc/unbound.conf
sync
printf 'DNS_REBUILD_OK: native configure, build, install and configuration checks\n'
