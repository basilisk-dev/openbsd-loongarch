#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/world-mk.conf
mount -u -w /
# Preserve a synced disk even when the first unsupported build rule fails.
trap 'status=$?; sync; if test "$status" -ne 0; then printf "WORLD_BUILD_FAILED: status %s\n" "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 6291456
pwd_mkdb -p /etc/master.passwd
mkdir -p /usr/obj /var/tmp /var/db /var/run
dev_mkdb
# Close the source-generator bootstrap cycle before the complete build.
# NOMAN applies only to these seed installs; make build below keeps defaults.
for name in yacc tsort awk m4 lex nm mktemp sort join lorder; do
    cd /usr/src/usr.bin/$name
    make obj
    make -j 2 NOMAN=yes all
    make NOMAN=yes install
done
printf 'WORLD_GENERATORS_OK: native source generators and archive-ordering tools installed\n'
cd /usr/src
make -j 2 obj
printf 'WORLD_OBJECTS_OK: release source object-directory traversal\n'
make build
printf 'WORLD_BUILD_OK: release make build completed\n'
sync
