#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/world-mk.conf
mount -u -w /
# Preserve a synced disk even when the first unsupported build rule fails.
trap 'status=$?; sync; if test "$status" -ne 0; then printf "WORLD_BUILD_FAILED: status %s\n" "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 6291456
pwd_mkdb -p /etc/master.passwd
mkdir -p /usr/obj /var/tmp /var/db
cd /usr/src
make -j 2 obj
printf 'WORLD_OBJECTS_OK: release source object-directory traversal\n'
make build
printf 'WORLD_BUILD_OK: release make build completed\n'
sync
