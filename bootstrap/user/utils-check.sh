#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin
export PATH
mount -u -w /
mkdir /work
cd /work
test "$(sysctl -n kern.ostype)" = OpenBSD
test "$(sysctl -n hw.machine)" = loongarch64
test "$(sysctl -n hw.ncpu)" = 1
hostname loongarch-test
test "$(hostname)" = loongarch-test
test "$(sysctl -n kern.hostname)" = loongarch-test
test "$(date -u -r 0 +%Y-%m-%dT%H:%M:%S)" = 1970-01-01T00:00:00
test "$(date -u -r 1835440496 +%Y-%m-%dT%H:%M:%S)" = 2028-02-29T12:34:56
test "$(env -i PORT_TEST=native /bin/sh -c 'printf "%s:%s" "$PORT_TEST" "${HOME-unset}"')" = native:unset
printf 'alpha:1\nbeta:2\nbeta:2\ngamma:3\n' | tee source > copy
cmp source copy
test "$(head -n 1 source)" = alpha:1
test "$(tail -n 1 source)" = gamma:3
test "$(cut -d : -f 1 source | uniq | tr a-z A-Z)" = 'ALPHA
BETA
GAMMA'
test "$(sed -n 's/^beta:\([0-9]\)$/value=\1/p' source)" = 'value=2
value=2'
test "$(wc -l < source | tr -d ' ')" = 4
sed -i 's/gamma/delta/' copy
test "$(tail -n 1 copy)" = delta:3
touch -t 202802291234.56 stamped
ln -s source link
test "$(readlink link)" = source
test "$(basename /work/source)" = source
test "$(dirname /work/source)" = /work
test "$(find . -type l -name link -print)" = ./link
test "$(find . -type f -name stamped -exec /bin/echo found {} \;)" = 'found ./stamped'
test "$(ls -1)" = 'copy
link
source
stamped'
ls -ln stamped
cd /
rm -r /work
sync
printf 'UTILS_OK: release inspection, pipelines, traversal and file mutation\n'
