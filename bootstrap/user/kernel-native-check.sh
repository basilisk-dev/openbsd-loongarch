#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/kernel-mk.conf
mount -u -w /
trap 'status=$?; sync; if test "$status" -ne 0; then printf "NATIVE_KERNEL_BUILD_FAILED: status %s\n" "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 3145728
pwd_mkdb -p /etc/master.passwd
mkdir -p /var/run /usr/obj/kernel-native
dev_mkdb
for name in yacc tsort awk nm mktemp; do
    cd /usr/src/usr.bin/$name
    make obj
    make -j 2 NOMAN=yes all
    make NOMAN=yes install
done
config -s /usr/src/sys -b /usr/obj/kernel-native /usr/src/sys/arch/loongarch64/conf/BRINGUP
cd /usr/obj/kernel-native
# Retained images may have generated files newer than copied source timestamps.
# Compare content so an old linker script cannot silently omit ELF metadata.
if ! cmp -s /usr/src/sys/arch/loongarch64/conf/kern.ldscript ld.script; then
    rm -f ld.script bsd
fi
make -j 2 bsd
make -q bsd
nm bsd > kernel-symbols
grep ' kernel_entry_pa$' kernel-symbols
grep ' main$' kernel-symbols
test -s bsd
cp bsd /bsd.native
sync
printf 'NATIVE_KERNEL_BUILD_OK: release config, native compiler and BSD make linked /bsd.native\n'
