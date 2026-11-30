#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
test "$(id -un)" = root
test "$(id -u)" = 0
test "$HOME" = /root
test "$SHELL" = /bin/ksh
test -O /bin/ksh
test -O /etc/master.passwd
su -m porttest -c 'test "$(/usr/bin/id -u)" = 1000 && test "$(/usr/bin/id -g)" = 1000 && test "$(/usr/bin/id -un)" = porttest && test ! -O /bin/ksh && test ! -r /etc/master.passwd && test ! -w /etc/passwd && ! /bin/cat /etc/spwd.db > /dev/null 2>&1'
printf 'LOGIN_OK: release getty/login, root identity and su credentials\n'
