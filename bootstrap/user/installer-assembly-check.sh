#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/kernel-mk.conf
trap 'status=$?; sync; if test "$status" -ne 0; then printf "INSTALLER_ASSEMBLY_FAILED: %s\n" "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 3145728
if test -f /mnt/native-world; then
    export MAKECONF=/etc/world-mk.conf
    for program in pax mknod tar mtree tic makefs rdsetroot; do
        command -v "$program"
    done
    test -s /usr/share/zoneinfo/UTC
    printf 'INSTALLER_ASSEMBLY_NATIVE_TOOLS: using installed native world tools\n'
else
    cp /mnt/pax /bin/pax
    cd /
    /bin/pax -r -pe -f /mnt/support.tar
    ln -sf /usr/obj/installer/instbin /sbin/mknod
    ln -sf /usr/obj/installer/instbin /bin/tar
    cd /usr/src/usr.sbin/mtree
    make obj
    make -j 2 NOMAN=yes LDSTATIC=-static all
    make NOMAN=yes LDSTATIC=-static install
fi
cp /mnt/disktab /etc/disktab
cp -Rp /mnt/loongarch64 /usr/src/distrib/
mkdir -p /usr/src/share
cp -Rp /mnt/termtypes /usr/src/share/
export DESTDIR=/usr/obj/installer-dest
mkdir -p "$DESTDIR/dev" "$DESTDIR/etc/ssl" "$DESTDIR/etc/signify" \
    "$DESTDIR/usr/share"
# crunchgen matches archive paths against DESTDIR when selecting library objects.
# Supply the same native libraries used by the initial utility build there.
mkdir -p "$DESTDIR/usr/lib"
for library in util m tls ssl crypto event c z; do
    cp -p /usr/lib/lib${library}.a "$DESTDIR/usr/lib/"
done
cp /mnt/cert.pem "$DESTDIR/etc/ssl/"
cp /mnt/openbsd-80-base.pub "$DESTDIR/etc/signify/"
test -e "$DESTDIR/usr/share/zoneinfo" || ln -s /usr/share/zoneinfo "$DESTDIR/usr/share/zoneinfo"
cd /mnt/makedev
m4 -I. MAKEDEV.mi > "$DESTDIR/dev/MAKEDEV"
sh -n "$DESTDIR/dev/MAKEDEV"
cp /mnt/bsd.ramdisk /usr/obj/installer/bsd
cd /usr/src/distrib/loongarch64/ramdisk
# A completed world may already have an obj link to its standard object tree.
# Select the directory containing the qualified instbin and RAMDISK kernel.
if test -L obj; then
    rm obj
fi
test ! -e obj
ln -s /usr/obj/installer obj
# Script-only runlist updates must not rebuild the qualified crunch binary.
# Verify that the generated utility configuration is unchanged before marking
# its cached dependencies current. A changed utility list needs a native build.
cd /usr/obj/installer
awk -f /usr/src/distrib/miniroot/makeconf.awk \
    /usr/src/distrib/loongarch64/ramdisk/list > instbin.conf.check
# makeconf enumerates awk arrays, whose order differs across awk builds.
# Compare directives with individual program entries, retaining argument order
# within all other directives (including the library link order).
for conf in instbin.conf instbin.conf.check; do
    awk 'NF && $1 !~ /^#/ {
        if ($1 == "progs") {
            for (i = 2; i <= NF; i++) print "progs " $i
        } else { $1 = $1; print }
    }' "$conf" | sort > "$conf.normalized"
done
cmp instbin.conf.normalized instbin.conf.check.normalized
rm instbin.conf.check instbin.conf.normalized instbin.conf.check.normalized
touch instbin.conf instbin.mk instbin.cache instbin.c instbin
cd /usr/src/distrib/loongarch64/ramdisk
# Exercise the release runlist and mr.fs/bsd.rd rules with that native binary.
make OSrev=80 bsd.rd
cd /usr/obj/installer
test -c mr.fs.d/dev/console
test -b mr.fs.d/dev/rd0a
test -s mr.fs.d/etc/signify/openbsd-80-base.pub
test -s mr.fs.d/etc/ssl/cert.pem
test -s mr.fs.d/usr/share/misc/termcap
test -s mr.fs.d/var/tzlist
grep '^America/New_York$' mr.fs.d/var/tzlist
./instbin chroot "$PWD/mr.fs.d" /bin/ksh -c 'set -e; test "$(arch -s)" = loongarch64; /bin/ksh -n /install.sub; /bin/ksh -n /install.md; /bin/ksh -n /.profile'
printf 'INSTALLER_ASSEMBLY_ROOT_OK: release runlist, devices, data and chroot shell\n'
rdsetroot -x bsd.rd extracted-installer.fs
cmp mr.fs extracted-installer.fs
cp bsd.rd /bsd.installer.native
sync
printf 'INSTALLER_ASSEMBLY_BUILD_OK: native tools embedded complete installer root\n'
