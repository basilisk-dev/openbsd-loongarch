#!/bin/sh
set -eu
[ "$(/bin/echo native | /bin/cat)" = native ]
[ "$(/bin/cat /etc/port-status)" = 'OpenBSD LoongArch root-mount fixture; no userland is installed.' ]
/bin/test 7 -gt 3
/usr/bin/true
if /usr/bin/false; then exit 130; fi
[ "$(/bin/pwd)" = / ]
sum=0
for i in 1 2 3 4; do sum=$((sum+i)); done
[ "$sum" -eq 10 ]
export PORT_TEST=loongarch64
/bin/sh -c '[ "$PORT_TEST" = loongarch64 ]'
seen=no
trap 'seen=yes' USR1
kill -USR1 $$
[ "$seen" = yes ]
/bin/sleep 0.01
printf 'OpenBSD release shell: PASS\n'
