#!/bin/sh
set -eu
/bin/relro-check
/bin/dynamic-check
test "$(/dynamic/bin/echo shared libc | /dynamic/bin/cat)" = 'shared libc'
test "$(/dynamic/bin/printf '%s:%d' dynamic 42)" = dynamic:42
cd /etc
test "$(/dynamic/bin/pwd)" = /etc
/usr/bin/printf 'DYNAMIC_UTILITIES_OK\n'
