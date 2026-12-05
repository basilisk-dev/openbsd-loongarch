#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/world-mk.conf
trap 'status=$?; sync; if test "$status" -ne 0; then echo DNS_REBUILD_FAILED: status "$status"; /sbin/halt -p; fi' EXIT
case ${1:-} in
    '') rebuild=yes ;;
    --install-existing) rebuild=no ;;
    *) echo "usage: $0 [--install-existing]" >&2; exit 1 ;;
esac
ulimit -d 6291456
/sbin/ifconfig lo0 inet 127.0.0.1 up
/sbin/ifconfig lo0
for program in nsd unbound; do
    cd /usr/src/usr.sbin/$program
    if test "$rebuild" = yes; then
    # The wrapper clean target removes config.status as well as objects.
    make -f Makefile.bsd-wrapper clean
    make -f Makefile.bsd-wrapper config
    fi
    obj=$(make -f Makefile.bsd-wrapper -V .OBJDIR)
    grep -q '^/\* #undef NONBLOCKING_IS_BROKEN \*/' "$obj/config.h"
    printf 'DNS_CONFIGURE_OK: %s\n' "$program"
    if test "$rebuild" = yes; then
        make -f Makefile.bsd-wrapper -j 4 all
    fi
    grep -q '^/\* #undef NONBLOCKING_IS_BROKEN \*/' "$obj/config.h"
    make -f Makefile.bsd-wrapper install
    printf 'DNS_INSTALL_OK: %s\n' "$program"
done
# A make-build root need not contain installed /etc distribution files.
# Validate explicit local configurations without requiring live service state.
cat > /tmp/dns-rebuild-nsd.conf <<'CONFIG'
server:
    ip-address: 127.0.0.1
    chroot: ""
remote-control:
    control-enable: no
CONFIG
cat > /tmp/dns-rebuild-unbound.conf <<'CONFIG'
server:
    interface: 127.0.0.1
    chroot: ""
    module-config: "iterator"
remote-control:
    control-enable: no
CONFIG
/usr/sbin/nsd-checkconf /tmp/dns-rebuild-nsd.conf
/usr/sbin/unbound-checkconf /tmp/dns-rebuild-unbound.conf
sync
printf 'DNS_REBUILD_OK: native configuration, installation and configuration checks\n'
