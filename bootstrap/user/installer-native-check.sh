#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/kernel-mk.conf
trap 'status=$?; sync; if test "$status" -ne 0; then printf "NATIVE_INSTALLER_FAILED: %s\n" "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 3145728
cp -Rp /mnt/src/. /usr/src/
if test -f /mnt/native-world; then
    # Keep the libraries and generated headers from the completed native world.
    for library in tls ssl crypto event; do
        test -s /usr/lib/lib${library}.a
    done
    for program in m4 lex; do
        test -x /usr/bin/$program
    done
    export MAKECONF=/etc/world-mk.conf
    printf 'NATIVE_INSTALLER_NATIVE_LIBS: using installed native world prerequisites\n'
else
    cp -p /mnt/lib/*.a /usr/lib/
    cp -Rp /mnt/include/. /usr/include/
    cp -p /mnt/bin/* /usr/bin/
    printf 'NATIVE_INSTALLER_BOOTSTRAP_LIBS: using cross-built TLS, crypto and event archives\n'
fi
for program in sort join lorder compress hexdump; do
    cd /usr/src/usr.bin/$program
    make obj
    make -j 2 NOMAN=yes all
    make NOMAN=yes install
done
# A failed shell pipeline can leave manual.c present but incomplete. Rebuild
# the generated payload after installing both tools used by the release rules.
for program in disklabel fdisk; do
    rm -f /usr/obj/distrib/special/$program/manual.c \
        /usr/obj/distrib/special/$program/manual.o
done
test "$(printf 'installer generator\n' | gzip -9c | gzip -dc)" = 'installer generator'
test "$(printf A | hexdump -ve '1/1 "%02x"')" = 41
printf 'NATIVE_INSTALLER_GENERATORS_OK: gzip and hexdump pipelines\n'
for program in crunchgen; do
    cd /usr/src/usr.sbin/$program
    make obj
    make -j 2 NOMAN=yes all
    make NOMAN=yes install
done
cd /usr/src/distrib/special/libstubs
make obj
make -j 2 NOMAN=yes all
cp "$(make -V .OBJDIR)/libstubs.a" /usr/lib/
while read program; do
    cd /usr/src/distrib/special/"$program"
    make obj
    make -j 2 NOMAN=yes all
done < /mnt/programs
printf 'NATIVE_INSTALLER_OBJECTS_OK: all selected release special utilities built\n'
mkdir -p /usr/obj/installer
cd /usr/obj/installer
cp /mnt/instbin.conf .
crunchgen -f -E -D /usr/src -L /usr/lib instbin.conf
make -j 2 -f instbin.mk instbin
./instbin arch -s
./instbin ksh -c 'test "$(/usr/obj/installer/instbin arch -s)" = loongarch64'
./instbin ksh -c 'printf "NATIVE_INSTALLER_SHELL_OK\n"'
cp instbin /instbin.native
sync
printf 'NATIVE_INSTALLER_BUILD_OK: release multicall utility set linked and dispatched\n'
