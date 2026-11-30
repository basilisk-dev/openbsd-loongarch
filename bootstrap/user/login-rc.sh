#!/bin/sh
# Integration fixture only; full release rc/services are not installed yet.
set -eu
case "${1-}" in shutdown) exit 0 ;; esac
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
mount -u -w /
hash=$(encrypt -b 4 loongarch-test)
{
    printf 'root:%s:0:0:daemon:0:0:Charlie &:/root:/bin/ksh\n' "$hash"
    cat /etc/master.passwd.seed
} > /etc/master.passwd
chmod 600 /etc/master.passwd
pwd_mkdb -p /etc/master.passwd
test "$(id -u root)" = 0
test "$(id -u porttest)" = 1000
test "$(id -g porttest)" = 1000
printf 'ACCOUNT_DATABASE_OK\n'
exit 0
