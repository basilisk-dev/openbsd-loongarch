#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin
export PATH
trap 'status=$?; if test "$status" -ne 0; then printf "NETWORK_FAILED: status %s\n" "$status"; /sbin/halt -p; fi' EXIT
interface=${3:-vio0}
case "$interface" in vio0|em0) ;; *) exit 1 ;; esac
ifconfig lo0 inet 127.0.0.1 up
ifconfig "$interface" inet 10.0.2.15 netmask 255.255.255.0 up
ifconfig "$interface"
route -n add default 10.0.2.2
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
