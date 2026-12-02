#!/bin/sh
# Exercise dhcpleasectl and the running release daemon on the QEMU user network.
set -eu
work=$(mktemp -d /tmp/dhcp-reacquire.XXXXXXXX)
capture=
trap 'if test -n "$capture"; then kill -INT "$capture" 2>/dev/null || :; wait "$capture" || :; fi; rm -rf "$work"' EXIT
for cycle in 1 2 3; do
    tcpdump -n -l -s 1500 -vvv -i vio0 'udp and (port 67 or port 68)' > "$work/capture" 2>&1 &
    capture=$!
    attempts=0
    until grep -q 'listening on vio0' "$work/capture"; do
        attempts=$((attempts + 1)); test "$attempts" -lt 10
        kill -0 "$capture"
        sleep 1
    done
    dhcpleasectl -w 20 vio0
    dhcpleasectl -l vio0 > "$work/lease"
    cat "$work/lease"
    grep -q 'vio0 \[Bound\]' "$work/lease"
    grep -q 'inet 10.0.2.15 netmask 255.255.255.0' "$work/lease"
    sleep 1
    kill -INT "$capture"
    wait "$capture"
    capture=
    cat "$work/capture"
    grep -q 'DHCP:REQUEST' "$work/capture"
    grep -q 'DHCP:ACK' "$work/capture"
    route -n get default > "$work/route"
    grep -q 'gateway: 10.0.2.2' "$work/route"
    grep -q '^nameserver 10[.]0[.]2[.]3' /etc/resolv.conf
    ping -n -c 2 -w 5 10.0.2.2
    echo DHCP_REACQUIRE_OK:$cycle
done
