#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
trap 'status=$?; if test "$status" -ne 0; then printf "NETWORK_FAILED: status %s\n" "$status"; /sbin/halt -p; fi' EXIT
interface=${3:-vio0}
case "$interface" in vio0|em0|re0) ;; *) exit 1 ;; esac
ifconfig lo0 inet 127.0.0.1 up
if test "${4:-static}" = dhcp; then
    mount -u -w /
    pwd_mkdb -p /etc/master.passwd
    /sbin/resolvd -d -v > /tmp/resolvd.log 2>&1 &
    resolver_pid=$!
    /sbin/dhcpleased -d -v > /tmp/dhcpleased.log 2>&1 &
    daemon_pid=$!
    ifconfig "$interface" inet autoconf up
    attempts=0
    until ifconfig "$interface" | grep 'inet 10.0.2.15 netmask 0xffffff00'; do
        attempts=$((attempts + 1))
        if test "$attempts" -ge 30; then
            cat /tmp/dhcpleased.log
            exit 1
        fi
        sleep 1
    done
    route -n get default
    attempts=0
    until grep '^nameserver 10[.]0[.]2[.]3' /etc/resolv.conf; do
        attempts=$((attempts + 1))
        if test "$attempts" -ge 10; then
            cat /tmp/resolvd.log
            exit 1
        fi
        sleep 1
    done
    printf 'DHCP_RESOLVER_OK: resolvd installed the DHCP nameserver\n'
    printf 'DHCP_OK: address and default route assigned by release dhcpleased\n'
else
    ifconfig "$interface" inet 10.0.2.15 netmask 255.255.255.0 up
    route -n add default 10.0.2.2
fi
ifconfig "$interface"
route -n get 10.0.2.2
ping -n -c 3 -w 5 10.0.2.2
if test "${2:-ipv4}" = ipv6; then
    ifconfig lo0 inet6 ::1 prefixlen 128
    ifconfig "$interface" inet6 fec0::15 prefixlen 64
    ifconfig "$interface"
    # Let duplicate-address detection finish before opening the socket.
    sleep 2
    ping6 -n -c 3 -w 5 fec0::2
    /bin/network-check "$1" ipv6
else
    /bin/network-check "$1"
fi

if test "${4:-static}" = dhcp; then
    kill "$daemon_pid"
    wait "$daemon_pid"
    cat /tmp/dhcpleased.log
    kill "$resolver_pid"
    wait "$resolver_pid" || test "$?" -eq 143
    cat /tmp/resolvd.log
fi
