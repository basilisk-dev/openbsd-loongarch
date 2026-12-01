#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/kernel-mk.conf
trap 'status=$?; sync; if test "$status" -ne 0; then printf "INSTALLER_SUPPORT_FAILED: %s\n" "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 3145728
mkdir -p /usr/src/share /usr/lib/pkgconfig /usr/share/misc /usr/share/zoneinfo
cp -Rp /mnt/share/. /usr/src/share/
cp /mnt/disktab /etc/disktab
cp /mnt/pax /bin/pax
cd /usr/src/lib/libelf
make obj
make includes
make -j 2 NOMAN=yes NOPIC=yes NOPROFILE=yes all
make NOMAN=yes NOPIC=yes NOPROFILE=yes install
for directory in usr.bin/tic usr.sbin/zic usr.sbin/makefs usr.sbin/rdsetroot; do
    cd /usr/src/$directory
    make obj
    make -j 2 NOMAN=yes LDSTATIC=-static all
    make NOMAN=yes LDSTATIC=-static install
done
cd /usr/src/share/zoneinfo
make obj
make NOMAN=yes all
make NOMAN=yes install
tic -C -x -r -e vt100,vt220,dumb /usr/src/share/termtypes/termtypes.master > /tmp/installer-termcap
grep '^vt100|' /tmp/installer-termcap
grep '^vt220|' /tmp/installer-termcap
grep '^dumb|' /tmp/installer-termcap
test -s /usr/share/zoneinfo/UTC
printf 'INSTALLER_SUPPORT_DATA_OK: terminal entries and release timezone data\n'
mkdir -p /usr/obj/installer-support/root
cd /usr/obj/installer-support
printf 'native makefs and rdsetroot\n' > root/check
makefs -o disklabel=rdroot,minfree=0,density=8192 root.fs root
cp /mnt/bsd.ramdisk bsd.rd
test "$(rdsetroot -s bsd.rd)" -eq 8388608
rdsetroot bsd.rd root.fs
rdsetroot -x bsd.rd extracted.fs
cmp root.fs extracted.fs
printf 'INSTALLER_SUPPORT_EMBED_OK: native makefs and rdsetroot round trip\n'
cd /
/bin/pax -w -x ustar -f /installer-support.tar usr/bin/tic \
    usr/sbin/zic usr/sbin/makefs usr/sbin/rdsetroot usr/share/zoneinfo
test -s /installer-support.tar
sync
printf 'INSTALLER_SUPPORT_BUILD_OK: native image tools and data exported\n'
