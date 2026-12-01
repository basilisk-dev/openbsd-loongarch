#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
mount -u -w /
trap 'status=$?; sync; if test "$status" -ne 0; then printf "TCPDUMP_FAILED: status %s\n" "$status"; /sbin/halt -p; fi' EXIT
pwd_mkdb -p /etc/master.passwd
ifconfig lo0 inet 127.0.0.1 up
# Capture through libpcap's compiled filter and tcpdump's normal privsep path.
tcpdump -n -i lo0 -c 2 -w /tmp/loop.pcap 'icmp and host 127.0.0.1' > /tmp/capture.out 2> /tmp/capture.err &
capture=$!
ready=0
for attempt in 1 2 3 4 5 6 7 8 9 10; do
    if grep -q 'listening on lo0' /tmp/capture.err; then
        ready=1
        break
    fi
    sleep 1
done
if test "$ready" -ne 1; then
    cat /tmp/capture.err
    kill "$capture" || :
    exit 1
fi
ping -n -c 1 127.0.0.1
wait "$capture"
tcpdump -n -r /tmp/loop.pcap > /tmp/replay.out 2> /tmp/replay.err
cat /tmp/capture.err /tmp/replay.out
grep -q 'icmp: echo request' /tmp/replay.out
grep -q 'icmp: echo reply' /tmp/replay.out
test "$(wc -l < /tmp/replay.out)" -eq 2
printf 'TCPDUMP_OK: live filtered capture and pcap file decoding\n'
sync
